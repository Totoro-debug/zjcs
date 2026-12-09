param([Parameter(Mandatory)][string]$Workspace)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
$work = [IO.Path]::GetFullPath($Workspace)
python (Join-Path $PSScriptRoot 'prepare_story_camera_drag_validation.py') --workspace $work
if ($LASTEXITCODE -ne 0) { throw 'Camera drag validation staging failed.' }
$log = Join-Path $work ('camera-drag-' + [guid]::NewGuid().ToString('N') + '.log')
$previousValidation = $env:ZJCS_VALIDATION_DIR
try {
    $env:ZJCS_VALIDATION_DIR = $work
    $launch = Start-UnityOnIsolatedDesktop -Workspace $work -Editor 'D:/Tool/Unity/Editor/Unity.exe' -ArgumentList @(
        '-projectPath', ('"' + (Join-Path $work 'world-unity') + '"'), '-muteAudio', '-force-d3d11',
        '-job-worker-count', '2', '-gc-helper-count', '2',
        '-executeMethod', 'OpeningIslandEntryValidation.Run', '-logFile', ('"' + $log + '"'))
    $result = Wait-UnityOnIsolatedDesktop -Launch $launch -Log $log -TimeoutMinutes 30
    if ($result.ExitCode -ne 0 -or
        (Select-String -LiteralPath $log -Pattern '^[\w.]*Exception:|error CS\d+' -Quiet) -or
        -not (Select-String -LiteralPath $log -SimpleMatch 'STORY_CAMERA_DRAG_AUTO_START_PASSED' -Quiet) -or
        -not (Select-String -LiteralPath $log -SimpleMatch 'STORY_CAMERA_DRAG_RUNTIME_PASSED' -Quiet) -or
        -not (Select-String -LiteralPath $log -SimpleMatch 'STORY_CAMERA_DRAG_RESTORE_PASSED' -Quiet) -or
        -not (Select-String -LiteralPath $log -SimpleMatch 'OPENING_ISLAND_ENTRY_RUNTIME_PASSED' -Quiet)) {
        throw ('Camera drag runtime validation failed: ' + $log)
    }
    Write-Output ('STORY_CAMERA_DRAG_VALIDATION_PASSED: ' + $log)
} finally { $env:ZJCS_VALIDATION_DIR = $previousValidation }
