param([Parameter(Mandatory)][string]$Workspace)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
$work = [IO.Path]::GetFullPath($Workspace)
python (Join-Path $PSScriptRoot 'prepare_map10_chick_run_validation.py') --workspace $work
if ($LASTEXITCODE -ne 0) { throw 'Island chick-run staging failed.' }
$log = Join-Path $work ('map10-chick-run-' + [guid]::NewGuid().ToString('N') + '.log')
$launch = Start-UnityOnIsolatedDesktop -Workspace $work -Editor 'D:/Tool/Unity/Editor/Unity.exe' -ArgumentList @(
    '-projectPath', ('"' + (Join-Path $work 'world-unity') + '"'), '-muteAudio', '-force-d3d11',
    '-job-worker-count', '2', '-gc-helper-count', '2',
    '-executeMethod', 'OpeningIslandEntryValidation.Run', '-logFile', ('"' + $log + '"'))
$result = Wait-UnityOnIsolatedDesktop $launch $log 30
if ($result.ExitCode -ne 0 -or (Select-String -LiteralPath $log -Pattern 'Exception:|error CS\d+|Shader error' -Quiet)) {
    throw ('Island chick-run validation failed: ' + $log)
}
foreach ($marker in @('MAP10_CHICK_RUN_ORIGINAL_PLAYABLE_PASSED', 'MAP10_CHICK_NATIVE_MODEL_AND_RUN_PASSED', 'OPENING_ISLAND_ENTRY_RUNTIME_PASSED')) {
    if (-not (Select-String -LiteralPath $log -SimpleMatch $marker -Quiet)) { throw ('Missing chick-run result: ' + $marker) }
}
Write-Output ('MAP10_CHICK_RUN_VALIDATION_PASSED: ' + $log)
