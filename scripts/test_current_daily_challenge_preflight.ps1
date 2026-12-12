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
if (-not (Test-Path -LiteralPath (Join-Path $project 'Assets/Game/Editor/CurrentDailyChallengeDataValidation.cs'))) {
    throw 'Stage the isolated current data and validation fixture first.'
}
if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count) { throw 'The selected validation project is already in use.' }
$log=Join-Path $work ('current-daily-data-preflight-' + [guid]::NewGuid().ToString('N') + '.log')
$previousWork=$env:ZJCS_VALIDATION_DIR
$previousRepository=$env:ZJCS_REPOSITORY_ROOT
$process=$null
try {
    $env:ZJCS_VALIDATION_DIR=$work
    $env:ZJCS_REPOSITORY_ROOT=$repository
    $process=Start-UnityOnInternalDisplay -Editor 'D:/Tool/Unity/Editor/Unity.exe' -ArgumentList @(
        '-batchmode','-muteAudio','-quit','-job-worker-count','2','-gc-helper-count','2',
        '-projectPath',('"'+$project+'"'),'-executeMethod','Zjcs.Editor.ProjectTools.Validate',
        '-logFile',('"'+$log+'"'))
    Write-Output ('Current daily challenge project preflight PID '+$process.Id+' log: '+$log)
    $timer=[Diagnostics.Stopwatch]::StartNew()
    while (-not $process.WaitForExit(10000)) {
        if ($timer.Elapsed.TotalMinutes -gt 120 -or ((Test-Path -LiteralPath $log) -and
            (Select-String -LiteralPath $log -Pattern 'error CS\d+|Scripts have compiler errors' -Quiet))) {
            Stop-Process -Id $process.Id; $process.WaitForExit()
            throw ('Current daily challenge project preflight stopped: '+$log)
        }
    }
    $process.Refresh()
    if ($process.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -SimpleMatch 'Unity framework, official combat configuration, and Map10 assets validated.' -Quiet)) {
        throw ('Current daily challenge project preflight failed: '+$log)
    }
    Write-Output ('Current daily challenge project preflight passed: '+$log)
}
finally {
    if ($process -and -not $process.HasExited) { Stop-Process -Id $process.Id; $process.WaitForExit() }
    $env:ZJCS_VALIDATION_DIR=$previousWork
    $env:ZJCS_REPOSITORY_ROOT=$previousRepository
}
