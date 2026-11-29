[CmdletBinding(DefaultParameterSetName='Editor')]
param(
    [Parameter(Mandatory,ParameterSetName='Editor')][string]$ProjectPath,
    [Parameter(Mandatory,ParameterSetName='Player')][string]$Player,
    [string]$Editor = 'D:/Tool/Unity/Editor/Unity.exe',
    [ValidateRange(1,180)][int]$TimeoutMinutes = 30,
    [switch]$KeepOutput
)
$ErrorActionPreference = 'Stop'
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
. (Join-Path $PSScriptRoot 'windows_player_snapshot.ps1')
$work = New-ZjcsValidationWorkspace -Name 'bed-runtime'
if ($PSCmdlet.ParameterSetName -eq 'Editor') {
    $project = [IO.Path]::GetFullPath($ProjectPath)
    . (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
    Assert-HomeValidationProject -Repository $repository -Project $project
    if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
        $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
    }).Count) { throw 'The validation project is already running.' }
    if (-not (Test-Path -LiteralPath (Join-Path $project 'Assets/Game/Validation/HomeBed/HomeBedRuntimeValidation.cs'))) {
        throw 'Prepare the current independent source project before bed verification.'
    }
    $executable = $Editor
} else {
    $executable = Resolve-ZjcsWindowsPlayerSnapshot -PlayerPath $Player -Workspace $work -Repository $repository
}
$memory = Get-CimInstance Win32_OperatingSystem
if ($memory.FreePhysicalMemory -lt 4MB -or $memory.FreeVirtualMemory -lt 8MB) {
    throw 'Not enough available memory to start Unity verification.'
}
$names = @('ZJCS_BED_PROJECT','ZJCS_VALIDATION_DIR','ZJCS_REPOSITORY_ROOT','ZJCS_BATTLE_INPUT_AUTOMATION','ZJCS_HOME_BED_TIMEOUT_SECONDS')
$previous = @{}
foreach ($name in $names) { $previous[$name] = [Environment]::GetEnvironmentVariable($name) }
function Wait-BedValidationProcess($Process, [string]$Log) {
    $timer = [Diagnostics.Stopwatch]::StartNew()
    while (-not $Process.WaitForExit(10000)) {
        if ($timer.Elapsed.TotalMinutes -gt $TimeoutMinutes -or ((Test-Path -LiteralPath $Log) -and
            (Select-String -LiteralPath $Log -Pattern 'error CS\d+|Scripts have compiler errors' -Quiet))) {
            Stop-Process -Id $Process.Id
            throw "Bed validation stopped after timeout or compiler failure: $Log"
        }
    }
    $Process.Refresh()
}
try {
    $env:ZJCS_BED_PROJECT = $project
    $env:ZJCS_VALIDATION_DIR = $work
    $env:ZJCS_REPOSITORY_ROOT = $repository
    $env:ZJCS_BATTLE_INPUT_AUTOMATION = '1'
    $env:ZJCS_HOME_BED_TIMEOUT_SECONDS = [string]($TimeoutMinutes * 60)
    if ($PSCmdlet.ParameterSetName -eq 'Editor') {
        $importLog = Join-Path $work 'import.log'
        $process = Start-UnityOnInternalDisplay -Editor $executable -ArgumentList @(
            '-batchmode','-nographics','-quit','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
            '-projectPath',('"'+$project+'"'),'-executeMethod','HomeBedRuntimeValidation.Import',
            '-logFile',('"'+$importLog+'"'))
        $process.PriorityClass = 'BelowNormal'
        Write-Output "Bed import PID=$($process.Id): $work"
        Wait-BedValidationProcess $process $importLog
        if ($process.ExitCode -ne 0 -or -not (Select-String -LiteralPath $importLog -SimpleMatch 'HOME_BED_IMPORT_PASSED' -Quiet)) {
            throw "Bed import failed: $importLog"
        }
    }
    $log = Join-Path $work 'runtime.log'
    $arguments = @('-muteAudio','-force-d3d11','-job-worker-count','2','-gc-helper-count','2','-logFile',('"'+$log+'"'))
    if ($PSCmdlet.ParameterSetName -eq 'Editor') {
        $arguments += @('-projectPath',('"'+$project+'"'),'-executeMethod','HomeBedRuntimeValidation.Run')
    } else {
        $arguments += @('-screen-fullscreen','0','-screen-width','675','-screen-height','1463',
            '--zjcs-validate-home-bed',('"'+$work+'"'))
    }
    $process = Start-UnityOnInternalDisplay -Editor $executable -ArgumentList $arguments
    $process.PriorityClass = 'BelowNormal'
    Write-Output "Bed $($PSCmdlet.ParameterSetName) PID=$($process.Id): $work"
    Wait-BedValidationProcess $process $log
    $resultPath = Join-Path $work 'bed-result.json'
    if (-not (Test-Path -LiteralPath $resultPath)) { throw "Bed verification produced no result: $log" }
    $result = Get-Content -LiteralPath $resultPath -Raw | ConvertFrom-Json
    if ($process.ExitCode -ne 0 -or -not $result.passed) { throw "Bed verification failed: $($result.error) ($work)" }
    $frames = @('01-bed-repair-notice.png','02-bed-can-repair.png','03-bed-repair-dialog.png',
        '03b-bed-repair-effect.png','04-bed-repaired.png','05-bed-dialog-open.png',
        '06-bed-tip-level-0.png','07-bed-tip-level-1.png','08-bed-quick-receive-award.png',
        '10-bed-item-fast-tipdot.png','11-bed-fast-selection-dialog.png','12-bed-quick-off-dialog.png')
    foreach ($skinFrame in @('13-skin-4215-christmas.png','14-skin-4222-chinesestyle.png',
        '15-skin-4234-anniversary.png','16-skin-4244-odyssey.png','17-skin-4254-nonhuman.png',
        '18-skin-4257-halloween.png','19-skin-4201-default.png')) {
        $frames += $skinFrame, ('restored-' + $skinFrame)
    }
    foreach ($frame in $frames) {
        if (-not (Test-Path -LiteralPath (Join-Path $work $frame))) { throw "Missing rendered bed frame: $frame" }
    }
    Write-Output "HOME_BED_RUNTIME_PASSED: $($result.checks) checks; $work"
} finally {
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name, $previous[$name]) }
    # Retain rendered frames for inspection; cleanup is restricted to the owning session.
}
