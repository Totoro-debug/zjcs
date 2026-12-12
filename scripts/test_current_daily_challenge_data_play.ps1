param([Parameter(Mandatory)][string]$Workspace)
$ErrorActionPreference='Stop'
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$work=[IO.Path]::GetFullPath($Workspace)
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
if ([IO.Path]::GetDirectoryName($work) -ne (Get-ZjcsValidationRoot) -or
    -not (Test-Path -LiteralPath (Join-Path $work '.zjcs-validation.json'))) {
    throw 'Use one owned validation workspace.'
}
$project=Join-Path $work 'source/unity'
if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count) { throw 'The selected validation project is already in use.' }
$log=Join-Path $work ('current-daily-data-play-' + [guid]::NewGuid().ToString('N') + '.log')
$previousWork=$env:ZJCS_VALIDATION_DIR
$previousRepository=$env:ZJCS_REPOSITORY_ROOT
$process=$null
try {
    $env:ZJCS_VALIDATION_DIR=$work
    $env:ZJCS_REPOSITORY_ROOT=$repository
    $env:ZJCS_SKILLS_AUTORUN='1'
    $env:ZJCS_BATTLE_INPUT_AUTOMATION='1'
    $env:ZJCS_BATTLE_HOSTS_ACCEPTANCE='1'
    $env:ZJCS_BATTLE_HOSTS_DIRECT='1'
    $env:ZJCS_BATTLE_HOSTS_ONLY='activityRunners'
    $process=Start-UnityOnInternalDisplay -Editor 'D:/Tool/Unity/Editor/Unity.exe' -ArgumentList @(
        '-muteAudio','-force-d3d11','-job-worker-count','2','-gc-helper-count','2',
        '-screen-width','608','-screen-height','1080','-projectPath',('"'+$project+'"'),
        '-executeMethod','Zjcs.Editor.Skills.SkillPlayModeAcceptance.Run','-logFile',('"'+$log+'"'))
    $process.PriorityClass='BelowNormal'
    Write-Output ('Current daily challenge battle validation PID '+$process.Id+' log: '+$log)
    $timer=[Diagnostics.Stopwatch]::StartNew()
    while (-not $process.WaitForExit(10000)) {
        if ($timer.Elapsed.TotalMinutes -gt 45 -or ((Test-Path -LiteralPath $log) -and
            (Select-String -LiteralPath $log -Pattern 'error CS\d+|Scripts have compiler errors' -Quiet))) {
            Stop-Process -Id $process.Id; $process.WaitForExit()
            throw ('Current daily challenge battle validation stopped: '+$log)
        }
    }
    $process.Refresh()
    if ($process.ExitCode -ne 0 -or
        -not (Select-String -LiteralPath $log -SimpleMatch '[Battle hosts] all four official activity configurations passed' -Quiet) -or
        -not (Select-String -LiteralPath $log -SimpleMatch '[Skills acceptance] passed' -Quiet)) {
        throw ('Current daily challenge battle validation failed: '+$log)
    }
    Write-Output ('Current daily challenge battle validation passed: '+$log)
}
finally {
    if ($process -and -not $process.HasExited) { Stop-Process -Id $process.Id; $process.WaitForExit() }
    $env:ZJCS_VALIDATION_DIR=$previousWork
    $env:ZJCS_REPOSITORY_ROOT=$previousRepository
}
