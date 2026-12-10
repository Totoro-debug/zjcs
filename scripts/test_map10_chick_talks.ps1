param([Parameter(Mandatory)][string]$Workspace, [string]$ResumeProfile)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
$work = [IO.Path]::GetFullPath($Workspace)
$prepare = @((Join-Path $PSScriptRoot 'prepare_map10_chick_talk_validation.py'), '--workspace', $work)
if ($ResumeProfile) { $prepare += @('--resume-profile', [IO.Path]::GetFullPath($ResumeProfile)) }
python @prepare
if ($LASTEXITCODE -ne 0) { throw 'Original chick talk staging failed.' }
$log = Join-Path $work ('map10-chick-talks-' + [guid]::NewGuid().ToString('N') + '.log')
$launch = Start-UnityOnIsolatedDesktop -Workspace $work -Editor 'D:/Tool/Unity/Editor/Unity.exe' -ArgumentList @(
    '-projectPath', ('"' + (Join-Path $work 'world-unity') + '"'), '-muteAudio', '-force-d3d11',
    '-job-worker-count', '2', '-gc-helper-count', '2',
    '-executeMethod', 'OpeningIslandEntryValidation.Run', '-logFile', ('"' + $log + '"'))
$result = Wait-UnityOnIsolatedDesktop $launch $log 30
if ($result.ExitCode -ne 0 -or (Select-String -LiteralPath $log -Pattern 'Exception:|error CS\d+|Shader error' -Quiet)) {
    throw ('Original chick talk validation failed: ' + $log)
}
foreach ($marker in @('MAP10_CHICKYELL_FIRST_PASSED', 'MAP10_CHICKYELL_REPEAT_PASSED',
    'MAP10_CHICKYELL2_FIRST_PASSED', 'MAP10_CHICKYELL2_REPEAT_PASSED',
    'MAP10_CHICKCHAT_FIRST_PASSED', 'MAP10_CHICKCHAT_REPEAT_PASSED',
    'MAP10_CHICK_TALKS_RESTORE_PASSED', 'OPENING_ISLAND_ENTRY_RUNTIME_PASSED')) {
    if (-not (Select-String -LiteralPath $log -SimpleMatch $marker -Quiet)) { throw ('Missing original talk result: ' + $marker) }
}
Write-Output ('MAP10_CHICK_TALKS_VALIDATION_PASSED: ' + $log)
