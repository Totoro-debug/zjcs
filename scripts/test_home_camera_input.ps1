[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [Parameter(Mandatory)][string]$Workspace,
    [string]$Editor = 'D:/Tool/Unity/Editor/Unity.exe',
    [ValidateRange(1,180)][int]$TimeoutMinutes = 20
)
$ErrorActionPreference = 'Stop'
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
$project = [IO.Path]::GetFullPath($ProjectPath)
$stage = [IO.Path]::GetFullPath($Workspace)
$base = [IO.Path]::GetFullPath((Join-Path $repository 'output/validation')) + [IO.Path]::DirectorySeparatorChar
if (-not $stage.StartsWith($base, [StringComparison]::OrdinalIgnoreCase) -or -not (Test-Path -LiteralPath $stage -PathType Container)) {
    throw 'Use an existing owned workspace under output/validation.'
}
Assert-HomeValidationProject -Repository $repository -Project $project
if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count) { throw 'Do not stage into a running validation project.' }
$work = New-ZjcsValidationWorkspace -Name 'home-camera-input'
$previous = @{}
foreach ($name in @('ZJCS_VALIDATION_DIR','ZJCS_CAMERA_INPUT_PROJECT','ZJCS_BATTLE_INPUT_AUTOMATION','ZJCS_REPOSITORY_ROOT')) {
    $previous[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
}
try {
    $env:ZJCS_VALIDATION_DIR = $stage
    & python (Join-Path $PSScriptRoot 'prepare_home_camera_input_validation.py') --project $project
    if ($LASTEXITCODE -ne 0) { throw 'Camera input staging failed.' }
    $env:ZJCS_VALIDATION_DIR = $work
    $env:ZJCS_CAMERA_INPUT_PROJECT = $project
    $env:ZJCS_BATTLE_INPUT_AUTOMATION = '1'
    $env:ZJCS_REPOSITORY_ROOT = $repository
    $log = Join-Path $work 'runtime.log'
    $process = Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList @('-batchmode','-nographics','-muteAudio',
        '-job-worker-count','2','-gc-helper-count','2','-projectPath',('"'+$project+'"'),
        '-executeMethod','HomeCameraInputValidation.Run','-logFile',('"'+$log+'"'))
    $process.PriorityClass = 'BelowNormal'
    Write-Output "Camera input validation PID=$($process.Id): $work"
    $timer = [Diagnostics.Stopwatch]::StartNew()
    while (-not $process.WaitForExit(10000)) {
        if ($timer.Elapsed.TotalMinutes -gt $TimeoutMinutes -or ((Test-Path -LiteralPath $log) -and
            (Select-String -LiteralPath $log -Pattern 'error CS\d+|Scripts have compiler errors' -Quiet))) {
            Stop-Process -Id $process.Id
            throw "Camera input validation timed out or could not compile: $log"
        }
    }
    $process.Refresh()
    if ($process.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -SimpleMatch 'HOME_CAMERA_INPUT_PASSED:' -Quiet)) {
        throw "Camera input validation failed: $log"
    }
    Write-Output "HOME_CAMERA_INPUT_PASSED: $work"
} finally {
    foreach ($entry in $previous.GetEnumerator()) { [Environment]::SetEnvironmentVariable($entry.Key, $entry.Value, 'Process') }
}
