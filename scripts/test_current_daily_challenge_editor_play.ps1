param([Parameter(Mandatory)][string]$Workspace)
$ErrorActionPreference='Stop'
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$work=[IO.Path]::GetFullPath($Workspace)
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
if ([IO.Path]::GetDirectoryName($work) -ne (Get-ZjcsValidationRoot) -or
    -not (Test-Path -LiteralPath (Join-Path $work '.zjcs-validation.json'))) { throw 'Use one owned validation workspace.' }
$project=Join-Path $work 'source/unity'
if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count) { throw 'The selected validation project is already in use.' }
$output=Join-Path $work ('current-daily-editor-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $output | Out-Null
$log=Join-Path $output 'editor.log'
$launch=$null
$previousBattleAutomation=$env:ZJCS_BATTLE_INPUT_AUTOMATION
$previousBattlesOnly=$env:ZJCS_CURRENT_DAILY_BATTLES_ONLY
try {
    $env:ZJCS_BATTLE_INPUT_AUTOMATION='1'
    $env:ZJCS_CURRENT_DAILY_BATTLES_ONLY='1'
    $launch=Start-UnityOnIsolatedDesktop -Workspace $work -Editor 'D:/Tool/Unity/Editor/Unity.exe' -ArgumentList @(
        '-muteAudio','-job-worker-count','1','-gc-helper-count','1','-projectPath',('"'+$project+'"'),
        '-executeMethod','Zjcs.Editor.CurrentDailyChallengePlayerPlayAcceptance.Run',
        '--zjcs-validate-daily-dungeon',('"'+$output+'"'),'--zjcs-current-daily-activities','-logFile',('"'+$log+'"'))
    Write-Output ('Current daily activity isolated worker '+$launch.WorkerId+' output: '+$output+' status: '+$launch.StatusPath)
    $timer=[Diagnostics.Stopwatch]::StartNew()
    while ($true) {
        try { $state=Get-Content -LiteralPath $launch.StatusPath -Raw | ConvertFrom-Json }
        catch { Start-Sleep -Milliseconds 200; continue }
        if ($state.WorkerId -ne $launch.WorkerId -or $state.CurrentDesktop -ne $launch.Desktop -or
            $state.CurrentDesktop -eq $state.InputDesktop) { throw 'Validation desktop identity changed.' }
        if ($state.Phase -eq 'failed') { throw $state.Error }
        if ($state.Phase -eq 'completed') { break }
        if (-not (Get-Process -Id $launch.WorkerId -ErrorAction SilentlyContinue)) { throw 'Validation worker exited without a result.' }
        $free=(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory
        if ($timer.Elapsed.TotalMinutes -gt 35 -or $free -lt 1572864 -or ((Test-Path -LiteralPath $log) -and
            (Select-String -LiteralPath $log -Pattern 'error CS\d+|Scripts have compiler errors' -Quiet))) {
            throw ('Current daily activity Editor stopped; free memory KB='+$free+'; output='+$output)
        }
        Start-Sleep -Seconds 5
    }
    $resultPath=Join-Path $output 'result.json'
    if ($state.ExitCode -ne 0 -or -not (Test-Path -LiteralPath $resultPath)) { throw ('Current daily activity Editor failed: '+$output) }
    $result=Get-Content -LiteralPath $resultPath -Raw | ConvertFrom-Json
    if (-not $result.passed -or -not (Select-String -LiteralPath $log -SimpleMatch '[Current daily challenge Player] Four actual battles' -Quiet)) {
        throw ('Current daily activity Editor did not pass: '+$output+' '+$result.error)
    }
    Write-Output ('Current daily activity Editor passed: '+$output)
}
finally {
    $env:ZJCS_BATTLE_INPUT_AUTOMATION=$previousBattleAutomation
    $env:ZJCS_CURRENT_DAILY_BATTLES_ONLY=$previousBattlesOnly
    if ($launch) {
        $worker=Get-CimInstance Win32_Process -Filter "ProcessId=$($launch.WorkerId)" -ErrorAction SilentlyContinue
        $config=$launch.StatusPath.Replace('-status.json','.json')
        if ($worker -and $worker.CommandLine -and $worker.CommandLine.Contains($config)) {
            Get-CimInstance Win32_Process -Filter "ParentProcessId=$($launch.WorkerId)" -ErrorAction SilentlyContinue |
                Where-Object { $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($log.Replace('\','/')) } |
                ForEach-Object { Stop-Process -Id $_.ProcessId -ErrorAction SilentlyContinue }
            Stop-Process -Id $launch.WorkerId -ErrorAction SilentlyContinue
        }
    }
}
