param(
    [string]$Editor = 'D:/Tool/Unity/Editor/Unity.exe',
    [string]$DependencyAssembliesPath = ''
)
$ErrorActionPreference = 'Stop'
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
if (-not $DependencyAssembliesPath) { $DependencyAssembliesPath = Join-Path $repository 'unity/Library/ScriptAssemblies' }
$assemblies = [IO.Path]::GetFullPath($DependencyAssembliesPath)
$work = New-ZjcsValidationWorkspace -Name 'rebate-confirmation-component'
$project = Join-Path $work 'component-project'
foreach ($folder in @('Assets/Runtime','Assets/Editor','Assets/Dependencies','Packages','ProjectSettings')) {
    [void](New-Item -ItemType Directory -Force -Path (Join-Path $project $folder))
}
Copy-Item -LiteralPath (Join-Path $repository 'unity/ProjectSettings/ProjectVersion.txt') -Destination (Join-Path $project 'ProjectSettings/ProjectVersion.txt')
@{dependencies=@{
    'com.unity.ugui'='1.0.0'; 'com.unity.textmeshpro'='3.0.6';
    'com.unity.modules.animation'='1.0.0'; 'com.unity.modules.audio'='1.0.0';
    'com.unity.modules.jsonserialize'='1.0.0'; 'com.unity.modules.ui'='1.0.0';
    'com.unity.modules.imgui'='1.0.0'; 'com.unity.modules.physics'='1.0.0';
    'com.unity.modules.physics2d'='1.0.0'; 'com.unity.modules.particlesystem'='1.0.0';
    'com.unity.modules.unitywebrequest'='1.0.0'; 'com.unity.modules.unitywebrequestaudio'='1.0.0';
    'com.unity.modules.unitywebrequesttexture'='1.0.0'; 'com.unity.modules.assetbundle'='1.0.0'
}} | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $project 'Packages/manifest.json') -Encoding utf8
# Reuse real compiled helper assemblies only. The controller under test is always
# compiled from current source. This component fixture does not accept a building,
# instantiate substitute product UI, or read/write any player profile.
$pending = [Collections.Generic.Queue[string]]::new()
$pending.Enqueue('Zjcs.Official.WorldUI'); $pending.Enqueue('Zjcs.Official.World.NativeLabelUI')
$visited = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
$proof = @{}
while ($pending.Count) {
    $name = $pending.Dequeue()
    if (-not $visited.Add($name)) { continue }
    if ($name -match '^(System($|\.)|mscorlib$|netstandard$|UnityEngine($|\.)|UnityEditor($|\.)|Unity\.TextMeshPro$)') { continue }
    $path = Join-Path $assemblies ($name+'.dll')
    if (-not (Test-Path -LiteralPath $path)) { throw "Missing real component dependency: $path" }
    $stream = [IO.File]::OpenRead($path)
    try {
        $pe = [Reflection.PortableExecutable.PEReader]::new($stream)
        $reader = [Reflection.Metadata.PEReaderExtensions]::GetMetadataReader($pe)
        foreach ($handle in $reader.AssemblyReferences) { $pending.Enqueue($reader.GetString($reader.GetAssemblyReference($handle).Name)) }
    } finally { if ($pe) { $pe.Dispose() }; $stream.Dispose() }
    $proof[$name] = @{path=$path; sha256=(Get-FileHash -LiteralPath $path).Hash.ToLowerInvariant()}
    Copy-Item -LiteralPath $path -Destination (Join-Path $project ('Assets/Dependencies/'+$name+'.dll'))
}
$controller = Join-Path $repository 'unity/Assets/Game/Runtime/Official/PayRebateUI/PayRebateConfirmTakeDialog.cs'
Copy-Item -LiteralPath $controller -Destination (Join-Path $project 'Assets/Runtime/PayRebateConfirmTakeDialog.cs')
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/rebate_confirmation_validation.cs') -Destination (Join-Path $project 'Assets/Editor/RebateConfirmationValidation.cs')
@{scope='Controller lifecycle only; current source, real Unity, recorded compiled helper dependencies. Not native UI or building acceptance.';
    controller_sha256=(Get-FileHash -LiteralPath $controller).Hash.ToLowerInvariant(); dependencies=$proof
} | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $work 'component-inputs.json') -Encoding utf8
$names = @('ZJCS_VALIDATION_DIR','ZJCS_REBATE_COMPONENT_PROJECT')
$previous = @{}
foreach ($name in $names) { $previous[$name] = [Environment]::GetEnvironmentVariable($name) }
try {
    $env:ZJCS_VALIDATION_DIR = $work
    $env:ZJCS_REBATE_COMPONENT_PROJECT = $project
    $log = Join-Path $work 'runtime.log'
    $process = Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList @('-projectPath',('"'+$project+'"'),
        '-batchmode','-nographics','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
        '-executeMethod','RebateConfirmationValidation.Run','-logFile',('"'+$log+'"'))
    $process.PriorityClass = 'BelowNormal'
    Write-Output "Rebate confirmation component PID=$($process.Id): $work"
    $timer = [Diagnostics.Stopwatch]::StartNew()
    while (-not $process.WaitForExit(10000)) {
        if ($timer.Elapsed.TotalMinutes -gt 15 -or (Get-CimInstance Win32_OperatingSystem).FreeVirtualMemory -lt 2MB -or
            ((Test-Path -LiteralPath $log) -and (Select-String -LiteralPath $log -Pattern 'error CS\d+|Scripts have compiler errors' -Quiet))) {
            Stop-Process -Id $process.Id
            throw "Component validation stopped after timeout, memory pressure or compiler failure: $log"
        }
    }
    $process.Refresh()
    $resultPath = Join-Path $work 'rebate-confirmation-result.json'
    if (-not (Test-Path -LiteralPath $resultPath)) { throw "Component validation produced no result: $log" }
    $result = Get-Content -LiteralPath $resultPath -Raw | ConvertFrom-Json
    if ($process.ExitCode -ne 0 -or -not $result.passed) { throw "Component validation failed: $($result.error) ($work)" }
    Write-Output "REBATE_CONFIRMATION_COMPONENT_PASSED: $($result.checks) real Unity lifecycle checks; $work"
} finally {
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name, $previous[$name]) }
}
