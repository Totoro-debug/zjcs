param([Parameter(Mandatory)][string]$Workspace)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
$work = [IO.Path]::GetFullPath($Workspace)
python (Join-Path $PSScriptRoot 'prepare_map10_task_story_validation.py') --workspace $work
if ($LASTEXITCODE -ne 0) { throw 'Failed to stage source task guides.' }
$log = Join-Path $work ('map10-task-guides-' + [guid]::NewGuid().ToString('N') + '.log')
$launch = Start-UnityOnIsolatedDesktop -Workspace $work -Editor 'D:/Tool/Unity/Editor/Unity.exe' -ArgumentList @(
    '-projectPath', ('"' + (Join-Path $work 'world-unity') + '"'), '-muteAudio', '-force-d3d11',
    '-job-worker-count', '2', '-gc-helper-count', '2',
    '-executeMethod', 'OpeningIslandEntryValidation.Run', '-logFile', ('"' + $log + '"'))
$result = Wait-UnityOnIsolatedDesktop $launch $log 30
if ($result.ExitCode -ne 0 -or (Select-String -LiteralPath $log -Pattern 'Exception:|error CS\d+|Shader error' -Quiet)) {
    throw ('Original task-guide validation failed: ' + $log)
}
foreach ($marker in @('MAP10_FIRST_TASK_REWARD_GUIDE_PASSED', 'MAP10_TASK_TRACKING_GUIDE_PASSED',
    'MAP10_TASK_GUIDES_RESTORE_PASSED', 'OPENING_ISLAND_ENTRY_RUNTIME_PASSED')) {
    if (-not (Select-String -LiteralPath $log -SimpleMatch $marker -Quiet)) { throw ('Missing task-guide result: ' + $marker) }
}
Write-Output ('MAP10_TASK_GUIDES_VALIDATION_PASSED: ' + $log)
