param([Parameter(Mandatory)][string]$Workspace)
$ErrorActionPreference='Stop'
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$work=[IO.Path]::GetFullPath($Workspace)
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
if ([IO.Path]::GetDirectoryName($work) -ne (Get-ZjcsValidationRoot) -or
    -not (Test-Path -LiteralPath (Join-Path $work '.zjcs-validation.json'))) { throw 'Use one owned validation workspace.' }
$player=Join-Path $work 'Player/Zjcs.exe'
if (-not (Test-Path -LiteralPath $player)) { throw 'Build this workspace Player first.' }
$output=Join-Path $work ('current-daily-player-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $output | Out-Null
$log=Join-Path $output 'player.log'
$oldWork=$env:ZJCS_VALIDATION_DIR
$oldRepository=$env:ZJCS_REPOSITORY_ROOT
$process=$null
try {
    $env:ZJCS_VALIDATION_DIR=$work
    $env:ZJCS_REPOSITORY_ROOT=$repository
    $process=Start-UnityOnInternalDisplay -Editor $player -ArgumentList @(
        '-screen-fullscreen','0','-screen-width','450','-screen-height','800','-muteAudio',
        '--zjcs-validate-daily-dungeon',('"'+$output+'"'),'--zjcs-current-daily-activities','-logFile',('"'+$log+'"'))
    Write-Output ('Current daily activity Player PID '+$process.Id+' output: '+$output)
    $timer=[Diagnostics.Stopwatch]::StartNew()
    while (-not $process.WaitForExit(10000)) {
        if ($timer.Elapsed.TotalMinutes -gt 35) {
            Stop-Process -Id $process.Id; $process.WaitForExit()
            throw ('Current daily activity Player timed out: '+$output)
        }
    }
    $process.Refresh()
    $resultPath=Join-Path $output 'result.json'
    if ($process.ExitCode -ne 0 -or -not (Test-Path -LiteralPath $resultPath)) { throw ('Current daily activity Player failed: '+$output) }
    $result=Get-Content -LiteralPath $resultPath -Raw | ConvertFrom-Json
    if (-not $result.passed -or -not (Select-String -LiteralPath $log -SimpleMatch '[Current daily challenge Player] Four actual battles' -Quiet)) {
        throw ('Current daily activity Player did not pass: '+$output+' '+$result.error)
    }
    Write-Output ('Current daily activity Player passed: '+$output)
}
finally {
    if ($process -and -not $process.HasExited) { Stop-Process -Id $process.Id; $process.WaitForExit() }
    $env:ZJCS_VALIDATION_DIR=$oldWork
    $env:ZJCS_REPOSITORY_ROOT=$oldRepository
}
