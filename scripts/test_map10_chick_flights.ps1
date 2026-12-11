param([Parameter(Mandatory)][string]$Workspace, [string]$ResumeProfile)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
$work = [IO.Path]::GetFullPath($Workspace)
$prepare = @((Join-Path $PSScriptRoot 'prepare_map10_chick_flight_validation.py'), '--workspace', $work)
if ($ResumeProfile) { $prepare += @('--resume-profile', [IO.Path]::GetFullPath($ResumeProfile)) }
python @prepare
if ($LASTEXITCODE -ne 0) { throw 'Original island flight staging failed.' }
$log = Join-Path $work ('map10-chick-flights-' + [guid]::NewGuid().ToString('N') + '.log')
$launch = Start-UnityOnIsolatedDesktop -Workspace $work -Editor 'D:/Tool/Unity/Editor/Unity.exe' -ArgumentList @(
    '-projectPath', ('"' + (Join-Path $work 'world-unity') + '"'), '-muteAudio', '-force-d3d11',
    '-job-worker-count', '2', '-gc-helper-count', '2',
    '-executeMethod', 'OpeningIslandEntryValidation.Run', '-logFile', ('"' + $log + '"'))
$result = Wait-UnityOnIsolatedDesktop $launch $log 30
if ($result.ExitCode -ne 0 -or (Select-String -LiteralPath $log -Pattern 'Exception:|error CS\d+|Shader error' -Quiet)) {
    throw ('Original island flight validation failed: ' + $log)
}
foreach ($marker in @('MAP10_CHICKFLY_AUTO_TRIGGER_PASSED', 'MAP10_CHICKFLY_FULL_GRAPH_PASSED',
    'MAP10_CHICKFLY2_AUTO_TRIGGER_PASSED', 'MAP10_CHICKFLY2_FULL_GRAPH_PASSED',
    'MAP10_CHICK_FLIGHTS_RESTORE_PASSED', 'OPENING_ISLAND_ENTRY_RUNTIME_PASSED')) {
    if (-not (Select-String -LiteralPath $log -SimpleMatch $marker -Quiet)) { throw ('Missing original flight result: ' + $marker) }
}
Write-Output ('MAP10_CHICK_FLIGHTS_VALIDATION_PASSED: ' + $log)
