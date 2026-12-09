param([Parameter(Mandatory)][string]$Workspace)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$work = [IO.Path]::GetFullPath($Workspace)
$project = Join-Path $work 'world-unity'
if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\', '/').Contains($project.Replace('\', '/'))
}).Count) { throw 'The selected validation project is already in use.' }
python (Join-Path $PSScriptRoot 'prepare_map10_entity_state_validation.py') --workspace $work
if ($LASTEXITCODE -ne 0) { throw 'Failed to stage island entity-state checks.' }
foreach ($name in @('OfficialMainlineMapRuntime.StoryEntityState.cs', 'OfficialMainlineMapRuntime.StoryValues.cs')) {
    $relative = 'Assets/Game/Runtime/Presentation/World/Mainline/' + $name
    if ((Get-FileHash -LiteralPath (Join-Path $repository ('unity/' + $relative))).Hash -ne
        (Get-FileHash -LiteralPath (Join-Path $project $relative)).Hash) {
        throw ('Stage current island condition code before testing: ' + $name)
    }
}
$log = Join-Path $work ('map10-entity-state-' + [guid]::NewGuid().ToString('N') + '.log')
$launch = Start-UnityOnIsolatedDesktop -Workspace $work -Editor 'D:/Tool/Unity/Editor/Unity.exe' -ArgumentList @(
    '-projectPath', ('"' + $project + '"'), '-muteAudio', '-force-d3d11',
    '-job-worker-count', '2', '-gc-helper-count', '2',
    '-executeMethod', 'OpeningIslandEntryValidation.Run', '-logFile', ('"' + $log + '"'))
$result = Wait-UnityOnIsolatedDesktop $launch $log 30
if ($result.ExitCode -ne 0 -or
    (Select-String -LiteralPath $log -Pattern 'error CS\d+|Shader error|Exception:|Scripts have compiler errors' -Quiet)) {
    throw ('Island entity-state runtime validation failed: ' + $log)
}
foreach ($marker in @('MAP10_ENTITY_STATE_CONDITION_PASSED', 'MAP10_REGION_CATALOG_PASSED',
    'MAP10_REGION_ENTRY_CONDITIONS_PASSED', 'FIRST_BATTLE_GRAPH_FINISH_PASSED', 'OPENING_ISLAND_ENTRY_RUNTIME_PASSED')) {
    if (-not (Select-String -LiteralPath $log -SimpleMatch $marker -Quiet)) {
        throw ('Missing island runtime validation result ' + $marker + ': ' + $log)
    }
}
Write-Output ('Island entity-state runtime validation passed: ' + $log)
