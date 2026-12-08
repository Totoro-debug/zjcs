param([Parameter(Mandatory)][string]$Workspace)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$work = [IO.Path]::GetFullPath($Workspace)
$project = Join-Path $work 'world-unity'
$fixture = Join-Path $project 'Assets/Editor/OpeningIslandEntryValidation/Map10DialogueGapValidation.cs'
if (-not (Test-Path -LiteralPath $fixture)) { throw 'Stage the current island validation project first.' }
if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\', '/').Contains($project.Replace('\', '/'))
}).Count) { throw 'The selected validation project is already in use.' }
foreach ($pair in @(
    @('scripts/fixtures/map10_dialogue_gap_validation.cs', 'Assets/Editor/OpeningIslandEntryValidation/Map10DialogueGapValidation.cs'),
    @('unity/Assets/Game/Runtime/Offline/Progression/OfflineGemForgeService.cs', 'Assets/Game/Runtime/Offline/Progression/OfflineGemForgeService.cs'),
    @('unity/Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.Dialogue.cs', 'Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.Dialogue.cs')
)) {
    if ((Get-FileHash -LiteralPath (Join-Path $repository $pair[0])).Hash -ne
        (Get-FileHash -LiteralPath (Join-Path $project $pair[1])).Hash) { throw 'The staged dialogue validation input changed.' }
}
$log = Join-Path $work ('map10-dialogue-gap-' + [guid]::NewGuid().ToString('N') + '.log')
$launch = Start-UnityOnIsolatedDesktop -Workspace $work -Editor 'D:/Tool/Unity/Editor/Unity.exe' -ArgumentList @(
    '-batchmode', '-nographics', '-quit', '-muteAudio', '-job-worker-count', '2', '-gc-helper-count', '2',
    '-projectPath', ('"' + $project + '"'), '-executeMethod', 'Map10DialogueGapValidation.Run',
    '-logFile', ('"' + $log + '"'))
Write-Output ('Map10 dialogue validation worker ' + $launch.WorkerId + ': ' + $log)
$result = Wait-UnityOnIsolatedDesktop $launch $log 60
if ($result.ExitCode -ne 0 -or
    (Select-String -LiteralPath $log -Pattern 'error CS\d+|Shader error|Exception:|Scripts have compiler errors' -Quiet) -or
    -not (Select-String -LiteralPath $log -SimpleMatch 'MAP10_DIALOGUE_GAP_PASSED' -Quiet) -or
    -not (Select-String -LiteralPath $log -SimpleMatch 'MAP10_CURRENT_GEM_FORGE_PASSED' -Quiet)) {
    throw ('Map10 dialogue validation failed: ' + $log)
}
Write-Output ('Map10 dialogue validation passed: ' + $log)
