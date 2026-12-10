param([Parameter(Mandatory)][string]$Workspace, [Parameter(Mandatory)][ValidateRange(0, 4)][int]$Region)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
$work = [IO.Path]::GetFullPath($Workspace)
python (Join-Path $PSScriptRoot 'prepare_map10_region_play_validation.py') --workspace $work --region $Region
if ($LASTEXITCODE -ne 0) { throw 'Failed to stage the actual regional playthrough.' }
$log = Join-Path $work ('map10-region-' + $Region + '-' + [guid]::NewGuid().ToString('N') + '.log')
$launch = Start-UnityOnIsolatedDesktop -Workspace $work -Editor 'D:/Tool/Unity/Editor/Unity.exe' -ArgumentList @(
    '-projectPath', ('"' + (Join-Path $work 'world-unity') + '"'), '-muteAudio', '-force-d3d11',
    '-job-worker-count', '2', '-gc-helper-count', '2',
    '-executeMethod', 'OpeningIslandEntryValidation.Run', '-logFile', ('"' + $log + '"'))
$result = Wait-UnityOnIsolatedDesktop $launch $log 30
if ($result.ExitCode -ne 0 -or (Select-String -LiteralPath $log -Pattern 'Exception:|error CS\d+|Shader error' -Quiet)) {
    throw ('Actual regional playthrough failed: ' + $log)
}
foreach ($marker in @("MAP10_REGION_${Region}_EIGHT_MODULES_PASSED", "MAP10_REGION_${Region}_RESTORE_PASSED", 'OPENING_ISLAND_ENTRY_RUNTIME_PASSED')) {
    if (-not (Select-String -LiteralPath $log -SimpleMatch $marker -Quiet)) { throw ('Missing regional playthrough result: ' + $marker) }
}
Write-Output ('MAP10_REGION_PLAY_PASSED: ' + $log)
