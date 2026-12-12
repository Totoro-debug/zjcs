param([Parameter(Mandatory)][string]$Workspace)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$work=[IO.Path]::GetFullPath($Workspace)
if ([IO.Path]::GetDirectoryName($work) -ne (Get-ZjcsValidationRoot) -or
    -not (Test-Path -LiteralPath (Join-Path $work '.zjcs-validation.json'))) { throw 'Use one owned validation workspace.' }
$marker=Get-Content -LiteralPath (Join-Path $work '.zjcs-validation.json') -Raw | ConvertFrom-Json
if ($marker.repository -ne $repository) { throw 'Wrong validation workspace repository.' }
$project=Join-Path $work 'source/unity'
if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count) { throw 'The selected validation project is already in use.' }
$output=Join-Path $work ('current-player-attachments-editor-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $output | Out-Null
$log=Join-Path $output 'editor.log'
$launch=$null
$previousOutput=$env:ZJCS_VALIDATION_DIR
try {
    $env:ZJCS_VALIDATION_DIR=$output
    $launch=Start-UnityOnIsolatedDesktop -Workspace $work -Editor 'D:/Tool/Unity/Editor/Unity.exe' -ArgumentList @(
        '-muteAudio','-job-worker-count','2','-gc-helper-count','2','-projectPath',('"'+$project+'"'),
        '-executeMethod','Zjcs.Editor.OfficialBattlePublicMovementAcceptance.RunIsolated',
        '-zjcs-player-attachments-output',('"'+$output+'"'),
        '-logFile',('"'+$log+'"'))
    Write-Output ('Current player attachments isolated worker '+$launch.WorkerId+' output: '+$output+' status: '+$launch.StatusPath)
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
        if ($timer.Elapsed.TotalMinutes -gt 20 -or $free -lt 1572864 -or ((Test-Path -LiteralPath $log) -and
            (Select-String -LiteralPath $log -Pattern 'error CS\d+|Scripts have compiler errors' -Quiet))) {
            throw ('Current player attachments Editor stopped; free memory KB='+$free+'; output='+$output)
        }
        Start-Sleep -Seconds 5
    }
    if ($state.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -SimpleMatch '[Current player attachments] Native StatusContent sorting group attached in real battle.' -Quiet) -or
        -not (Test-Path -LiteralPath (Join-Path $output 'public-movement-checkpoint.json')) -or
        -not (Test-Path -LiteralPath (Join-Path $output 'public-movement-preparing.png'))) {
        throw ('Current player attachments Editor failed: '+$output)
    }
    Write-Output ('Current player attachments Editor passed: '+$output)
}
finally {
    $env:ZJCS_VALIDATION_DIR=$previousOutput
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
