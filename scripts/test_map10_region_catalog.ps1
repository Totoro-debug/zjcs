param([Parameter(Mandatory)][string]$Workspace)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$work = [IO.Path]::GetFullPath($Workspace)
$project = Join-Path $work 'world-unity'
if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\', '/').Contains($project.Replace('\', '/'))
}).Count) { throw 'The selected validation project is already in use.' }
python (Join-Path $PSScriptRoot 'prepare_map10_region_catalog_validation.py') --workspace $work
if ($LASTEXITCODE -ne 0) { throw 'Failed to stage the island region checks.' }
foreach ($name in @('MainlineMapEntityRestore.cs', 'OfficialMainlineMapRuntime.StoryRegionEntry.cs',
    'OfficialMainlineMapRuntime.StoryValues.cs', 'OfficialMainlineMapRuntime.Lifecycle.cs',
    'OfficialMainlineMapRuntime.Puzzles.cs', 'OfficialMainlineNavigationModule.Navigation.cs')) {
    $relative = 'Assets/Game/Runtime/Presentation/World/Mainline/' + $name
    if ((Get-FileHash -LiteralPath (Join-Path $repository ('unity/' + $relative))).Hash -ne
        (Get-FileHash -LiteralPath (Join-Path $project $relative)).Hash) {
        throw ('Stage current opening island runtime modules before testing: ' + $name)
    }
}
$log = Join-Path $work ('map10-region-catalog-' + [guid]::NewGuid().ToString('N') + '.log')
$launch = Start-UnityOnIsolatedDesktop -Workspace $work -Editor 'D:/Tool/Unity/Editor/Unity.exe' -ArgumentList @(
    '-projectPath', ('"' + $project + '"'), '-muteAudio', '-force-d3d11',
    '-job-worker-count', '2', '-gc-helper-count', '2',
    '-executeMethod', 'OpeningIslandEntryValidation.Run', '-logFile', ('"' + $log + '"'))
Write-Output ('Island region validation worker ' + $launch.WorkerId + ': ' + $log)
$result = Wait-UnityOnIsolatedDesktop $launch $log 30
if ($result.ExitCode -ne 0 -or
    (Select-String -LiteralPath $log -Pattern 'error CS\d+|Shader error|Exception:|Scripts have compiler errors' -Quiet) -or
    -not (Select-String -LiteralPath $log -SimpleMatch 'MAP10_REGION_CATALOG_PASSED' -Quiet) -or
    -not (Select-String -LiteralPath $log -SimpleMatch 'MAP10_REGION_ENTRY_CONDITIONS_PASSED' -Quiet) -or
    -not (Select-String -LiteralPath $log -SimpleMatch 'OPENING_ISLAND_ENTRY_RUNTIME_PASSED' -Quiet)) {
    throw ('Island region runtime validation failed: ' + $log)
}
Write-Output ('Island region runtime validation passed: ' + $log)
