param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [string]$Editor = 'D:/Tool/Unity/Editor/Unity.exe'
)
$ErrorActionPreference = 'Stop'
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$project = [IO.Path]::GetFullPath($ProjectPath)
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
Assert-HomeValidationProject -Repository $repository -Project $project
if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count) { throw 'The independent validation project is already running.' }
$manifest = Get-Content (Join-Path $repository 'assets/reference/region-language-graphics-source-manifest.json') -Raw | ConvertFrom-Json
foreach ($output in $manifest.outputs.PSObject.Properties) {
    $path = Join-Path $project $output.Name.Substring(6)
    if (-not (Test-Path -LiteralPath $path) -or (Get-FileHash -LiteralPath $path).Hash.ToLowerInvariant() -ne $output.Value) {
        throw "Stage the selected regional language module in the independent project first: $path"
    }
}
$fixture = Join-Path $project 'Assets/Editor/RegionLanguageGraphicsValidation'
[void](New-Item -ItemType Directory -Force -Path $fixture)
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/region_language_graphics_validation.cs') -Destination (Join-Path $fixture 'RegionLanguageGraphicsValidation.cs')
@{
    name = 'Zjcs.Validation.RegionLanguageGraphics'; includePlatforms = @('Editor')
    references = @('Launch','Zjcs.Official.LanguageGraphics','Zjcs.Official.WorldUI',
        'Zjcs.Official.World.MainlineMiniMapHud','Zjcs.Official.World.NativeMap13Labels',
        'Zjcs.Official.World.NativeLabelUI','Unity.ugui')
} | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $fixture 'Zjcs.Validation.RegionLanguageGraphics.asmdef') -Encoding utf8
$work = New-ZjcsValidationWorkspace -Name 'native-region-language-graphics'
$names = @('ZJCS_VALIDATION_DIR','ZJCS_LANGUAGE_GRAPHICS_PROJECT')
$previous = @{}
foreach ($name in $names) { $previous[$name] = [Environment]::GetEnvironmentVariable($name) }
try {
    $env:ZJCS_VALIDATION_DIR = $work
    $env:ZJCS_LANGUAGE_GRAPHICS_PROJECT = $project
    $log = Join-Path $work 'runtime.log'
    $process = Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList @('-projectPath',('"'+$project+'"'),
        '-batchmode','-nographics','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
        '-executeMethod','RegionLanguageGraphicsValidation.Run','-logFile',('"'+$log+'"'))
    $process.PriorityClass = 'BelowNormal'
    $timer = [Diagnostics.Stopwatch]::StartNew()
    while (-not $process.WaitForExit(10000)) {
        if ($timer.Elapsed.TotalMinutes -gt 15 -or (Get-CimInstance Win32_OperatingSystem).FreeVirtualMemory -lt 2MB -or
            ((Test-Path -LiteralPath $log) -and (Select-String -LiteralPath $log -Pattern 'error CS\d+|Scripts have compiler errors' -Quiet))) {
            Stop-Process -Id $process.Id
            throw "Native language validation stopped after timeout, memory pressure or compiler failure: $log"
        }
    }
    $process.Refresh()
    $resultPath = Join-Path $work 'region-language-result.json'
    if (-not (Test-Path -LiteralPath $resultPath)) { throw "Native language validation produced no result: $log" }
    $result = Get-Content -LiteralPath $resultPath -Raw | ConvertFrom-Json
    if ($process.ExitCode -ne 0 -or -not $result.passed) { throw "Native language validation failed: $($result.error) ($work)" }
    Write-Output "REGION_LANGUAGE_GRAPHICS_PASSED: $($result.checks) real Unity lifecycle checks; $work"
} finally {
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name, $previous[$name]) }
}
