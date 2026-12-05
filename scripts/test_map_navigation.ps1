param(
    [Parameter(Mandatory)][string]$Workspace,
    [string]$Editor = 'D:/Tool/Unity/Editor/Unity.exe'
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$work = [IO.Path]::GetFullPath($Workspace)
if ([IO.Path]::GetDirectoryName($work) -ne (Join-Path $repository 'output/validation').Replace('/','\') -or
    -not (Test-Path -LiteralPath (Join-Path $work '.zjcs-validation.json'))) { throw 'Owned navigation workspace required.' }
$project = Join-Path $work 'world-unity'
if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count) { throw 'Navigation validation is already running.' }
$env:ZJCS_VALIDATION_DIR = $work
$env:ZJCS_REPOSITORY_ROOT = $repository
$log = Join-Path $work 'navigation.log'
$process = Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList @(
    '-batchmode', '-muteAudio', '-job-worker-count', '2', '-gc-helper-count', '2',
    '-screen-width', '608', '-screen-height', '1080',
    '-projectPath', ('"' + $project + '"'), '-executeMethod', 'MapNavigationValidation.Run',
    '-logFile', ('"' + $log + '"'))
$process.PriorityClass = 'BelowNormal'
Write-Output "Navigation validation PID=$($process.Id): $log"
$deadline = [DateTime]::UtcNow.AddMinutes(20)
while (-not $process.WaitForExit(10000)) {
    if ([DateTime]::UtcNow -gt $deadline) { Stop-Process -Id $process.Id; throw 'Owned navigation validation timed out.' }
}
if ($process.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -SimpleMatch 'MAP_NAVIGATION_PASSED' -Quiet)) {
    Select-String -LiteralPath $log -Pattern 'error CS|Exception:|MAP_NAVIGATION' -Context 0,8 | Select-Object -Last 12
    throw "Map navigation validation failed: $log"
}
Select-String -LiteralPath $log -Pattern 'MAP_NAVIGATION_' | ForEach-Object { $_.Line }
