[CmdletBinding(DefaultParameterSetName='Editor')]
param(
    [Parameter(Mandatory,ParameterSetName='Editor')][string]$ProjectPath,
    [Parameter(Mandatory,ParameterSetName='Player')][string]$Player,
    [string]$FromSave,
    [string]$Editor = 'D:/Tool/Unity/Editor/Unity.exe',
    [ValidateRange(1,180)][int]$TimeoutMinutes = 90,
    [switch]$FunctionalOnly,
    [switch]$DecorationsOnly,
    [switch]$RebateOnly
)
$ErrorActionPreference = 'Stop'
if (@($FunctionalOnly,$DecorationsOnly,$RebateOnly).Where({$_}).Count -gt 1) { throw 'Choose only one focused verification scope.' }
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
. (Join-Path $PSScriptRoot 'windows_player_snapshot.ps1')
$project = $null
if ($PSCmdlet.ParameterSetName -eq 'Editor') {
    $project = [IO.Path]::GetFullPath($ProjectPath)
    Assert-HomeValidationProject -Repository $repository -Project $project
    if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
        $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
    }).Count) { throw 'The independent validation project is already running.' }
}
if ($FromSave) {
    $inputSave = [IO.Path]::GetFullPath($FromSave).TrimEnd('\','/')
    $validationRoot = (Get-ZjcsValidationRoot).TrimEnd('\','/')
    if (-not $inputSave.StartsWith($validationRoot + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
        throw 'Only isolated validation saves may be used.'
    }
    Assert-ZjcsValidationTree $inputSave
} elseif ($FunctionalOnly -or $DecorationsOnly) {
    throw 'Focused verification requires an isolated owned-building save.'
}
$memory = Get-CimInstance Win32_OperatingSystem
if ($memory.FreePhysicalMemory -lt 4MB -or $memory.FreeVirtualMemory -lt 8MB) { throw 'Insufficient memory for Unity validation.' }
$work = New-ZjcsValidationWorkspace -Name 'airship-runtime'
$executable = if ($PSCmdlet.ParameterSetName -eq 'Player') {
    Resolve-ZjcsWindowsPlayerSnapshot -PlayerPath $Player -Workspace $work -Repository $repository
} else { $Editor }
$before = @{}
if ($FromSave) {
    foreach ($file in Get-ChildItem -LiteralPath $inputSave -Recurse -Force -File) {
        $before[$file.FullName.Substring($inputSave.Length)] = (Get-FileHash -LiteralPath $file.FullName).Hash
    }
}
$saveRoot = Join-Path $work 'input-saves'
if ($FromSave) {
    Copy-Item -LiteralPath $inputSave -Destination $saveRoot -Recurse
    Assert-ZjcsValidationTree $inputSave
    $after = @(Get-ChildItem -LiteralPath $inputSave -Recurse -Force -File)
    if ($after.Count -ne $before.Count) { throw 'Input save changed while making its isolated snapshot.' }
    foreach ($file in $after) {
        $relative = $file.FullName.Substring($inputSave.Length)
        if (-not $before.ContainsKey($relative) -or (Get-FileHash -LiteralPath $file.FullName).Hash -ne $before[$relative] -or
            (Get-FileHash -LiteralPath ($saveRoot + $relative)).Hash -ne $before[$relative]) { throw 'Input save snapshot differs.' }
    }
} else {
    [void](New-Item -ItemType Directory -Path $saveRoot)
}
$names = @('ZJCS_AIRSHIP_PROJECT','ZJCS_AIRSHIP_SAVE_ROOT','ZJCS_VALIDATION_DIR','ZJCS_REPOSITORY_ROOT','ZJCS_BATTLE_INPUT_AUTOMATION','ZJCS_AIRSHIP_FUNCTIONAL_ONLY','ZJCS_AIRSHIP_DECORATIONS_ONLY','ZJCS_AIRSHIP_REBATE_ONLY')
$previous = @{}
foreach ($name in $names) { $previous[$name] = [Environment]::GetEnvironmentVariable($name) }
try {
    $env:ZJCS_AIRSHIP_PROJECT = $project
    $env:ZJCS_AIRSHIP_SAVE_ROOT = $saveRoot
    $env:ZJCS_VALIDATION_DIR = $work
    $env:ZJCS_REPOSITORY_ROOT = $repository
    $env:ZJCS_BATTLE_INPUT_AUTOMATION = '1'
    $env:ZJCS_AIRSHIP_FUNCTIONAL_ONLY = if ($FunctionalOnly) { '1' } else { '' }
    $env:ZJCS_AIRSHIP_DECORATIONS_ONLY = if ($DecorationsOnly) { '1' } else { '' }
    $env:ZJCS_AIRSHIP_REBATE_ONLY = if ($RebateOnly) { '1' } else { '' }
    $log = Join-Path $work 'runtime.log'
    $arguments = @('-muteAudio','-force-d3d11','-job-worker-count','2','-gc-helper-count','2',
        '-logFile',('"'+$log+'"'))
    if ($PSCmdlet.ParameterSetName -eq 'Editor') {
        $arguments += @('-projectPath',('"'+$project+'"'),'-executeMethod','HomeAirshipRuntimeValidation.Run')
    } else {
        $arguments += @('-screen-fullscreen','0','-screen-width','675','-screen-height','1463',
            '--zjcs-validate-home-airship',('"'+$work+'"'))
    }
    $process = Start-UnityOnInternalDisplay -Editor $executable -ArgumentList $arguments
    $process.PriorityClass = 'BelowNormal'
    Write-Output "Airship $($PSCmdlet.ParameterSetName) runtime PID=$($process.Id): $work"
    $timer = [Diagnostics.Stopwatch]::StartNew()
    while (-not $process.WaitForExit(10000)) {
        if ($timer.Elapsed.TotalMinutes -gt $TimeoutMinutes -or
            (Get-CimInstance Win32_OperatingSystem).FreeVirtualMemory -lt 2MB -or
            ((Test-Path -LiteralPath $log) -and (Select-String -LiteralPath $log -Pattern 'error CS\d+|Scripts have compiler errors' -Quiet))) {
            Stop-Process -Id $process.Id
            throw "Airship runtime stopped after timeout, memory pressure or compiler failure: $log"
        }
    }
    $process.Refresh()
    $resultPath = Join-Path $work 'airship-result.json'
    if (-not (Test-Path -LiteralPath $resultPath)) { throw "Airship produced no result: $log" }
    $result = Get-Content -LiteralPath $resultPath -Raw | ConvertFrom-Json
    if ($process.ExitCode -ne 0 -or -not $result.passed) { throw "Airship failed: $($result.error) ($work)" }
    $scope = if ($RebateOnly) { 'rebate' } elseif ($DecorationsOnly) { 'decorations' } elseif ($FunctionalOnly) { 'functional' } else { 'all' }
    if ($result.scope -ne $scope) { throw "Unexpected Airship verification scope: $($result.scope)" }
    $frames = @('04-airship-functional','05-native-message-over-repair','06-native-message-reused')
    if ($DecorationsOnly) { $frames = @('07-airship-duck','08-airship-duck-snow','09-airship-snow','10-airship-default') }
    elseif (-not $FunctionalOnly) {
        $frames += @('01-airship-notice','02-airship-unlock','03-airship-unlock-restored',
            '07-airship-duck','08-airship-duck-snow','09-airship-snow','10-airship-default')
    }
    if ($RebateOnly) { $frames = @('rebate-01-home-introduction','rebate-02-menu-recommendation','rebate-03-native-award','rebate-04-airship-banner') }
    foreach ($name in $frames) {
        if (-not (Test-Path -LiteralPath (Join-Path $work ($name + '.png')))) { throw "Missing Airship rendering: $name" }
    }
    Write-Output "HOME_AIRSHIP_RUNTIME_PASSED: $($result.checks) checks ($scope); $work"
} finally {
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name, $previous[$name]) }
}
