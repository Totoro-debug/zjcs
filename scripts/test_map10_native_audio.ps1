param([Parameter(Mandatory)][string]$Workspace)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
$work = [IO.Path]::GetFullPath($Workspace)
python (Join-Path $PSScriptRoot 'prepare_map10_native_audio_validation.py') --workspace $work
if ($LASTEXITCODE -ne 0) { throw 'Native island audio validation staging failed.' }
$log = Join-Path $work ('map10-native-audio-' + [guid]::NewGuid().ToString('N') + '.log')
$launch = Start-UnityOnIsolatedDesktop -Workspace $work -Editor 'D:/Tool/Unity/Editor/Unity.exe' -ArgumentList @(
    '-projectPath', ('"' + (Join-Path $work 'world-unity') + '"'), '-muteAudio', '-force-d3d11',
    '-job-worker-count', '2', '-gc-helper-count', '2',
    '-executeMethod', 'OpeningIslandEntryValidation.Run', '-logFile', ('"' + $log + '"'))
$result = Wait-UnityOnIsolatedDesktop $launch $log 30
if ($result.ExitCode -ne 0 -or (Select-String -LiteralPath $log -Pattern 'Exception:|error CS\d+|Shader error' -Quiet)) {
    throw ('Native island audio validation failed: ' + $log)
}
foreach ($marker in @('MAP10_NATIVE_AUDIO_ENTRY_PASSED', 'MAP10_NATIVE_AUDIO_EXIT_PASSED',
    'MAP10_NATIVE_AUDIO_PACKAGE_DELIVERY_PASSED',
    'MAP10_NATIVE_AUDIO_ALL_VOICES_PASSED',
    'MAP10_NATIVE_AUDIO_BATTLE_PAUSE_PASSED', 'MAP10_NATIVE_AUDIO_BATTLE_RESUME_PASSED',
    'STORY_CAMERA_DRAG_AUTO_START_PASSED', 'STORY_CAMERA_DRAG_RESTORE_PASSED', 'OPENING_ISLAND_ENTRY_RUNTIME_PASSED')) {
    if (-not (Select-String -LiteralPath $log -SimpleMatch $marker -Quiet)) { throw ('Missing native audio result: ' + $marker) }
}
Write-Output ('MAP10_NATIVE_AUDIO_VALIDATION_PASSED: ' + $log)
