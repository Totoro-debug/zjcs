param([Parameter(Mandatory)][string]$Workspace)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$work = [IO.Path]::GetFullPath($Workspace)
$project = Join-Path $work 'world-unity'
if ([IO.Path]::GetDirectoryName($work) -ne (Join-Path $repository 'output/validation') -or
    -not (Test-Path -LiteralPath (Join-Path $work '.zjcs-validation.json'))) {
    throw 'Use an owned validation workspace.'
}
if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\', '/').Contains($project.Replace('\', '/'))
}).Count) { throw 'The selected validation project is already in use.' }
$folder = Join-Path $project 'Assets/Editor/StoryEntityPlayableOperationValidation'
if (-not (Test-Path -LiteralPath (Join-Path $project 'Assets/Game/Runtime/Presentation/World'))) {
    throw 'Stage the current island validation project first.'
}
New-Item -ItemType Directory -Path $folder -Force | Out-Null
Copy-Item -LiteralPath (Join-Path $repository 'scripts/fixtures/story_entity_playable_operation_validation.cs') -Destination (Join-Path $folder 'StoryEntityPlayableOperationValidation.cs')
$definition = @{
    name = 'Zjcs.Validation.StoryEntityPlayableOperation'; includePlatforms = @('Editor')
    references = @('Zjcs.Presentation.World', 'Zjcs.Official.EntityViewPlayables', 'Zjcs.Official.EntityWorldStages')
}
[IO.File]::WriteAllText((Join-Path $folder 'Zjcs.Validation.StoryEntityPlayableOperation.asmdef'), ($definition | ConvertTo-Json), [Text.UTF8Encoding]::new($false))
foreach ($file in @('OfficialMainlineMapRuntime.StoryAdapter.cs', 'OfficialMainlineMapRuntime.StoryEntityPlayables.cs', 'OfficialMainlineMapRuntime.StoryEntityPlayables.cs.meta')) {
    $relative = 'Assets/Game/Runtime/Presentation/World/Mainline/' + $file
    Copy-Item -LiteralPath (Join-Path $repository ('unity/' + $relative)) -Destination (Join-Path $project $relative)
}
$log = Join-Path $work ('story-entity-playable-' + [guid]::NewGuid().ToString('N') + '.log')
$launch = Start-UnityOnIsolatedDesktop -Workspace $work -Editor 'D:/Tool/Unity/Editor/Unity.exe' -ArgumentList @(
    '-batchmode', '-nographics', '-quit', '-muteAudio', '-job-worker-count', '2', '-gc-helper-count', '2',
    '-projectPath', ('"' + $project + '"'), '-executeMethod', 'StoryEntityPlayableOperationValidation.Run', '-logFile', ('"' + $log + '"'))
$result = Wait-UnityOnIsolatedDesktop $launch $log 30
if ($result.ExitCode -ne 0 -or
    (Select-String -LiteralPath $log -Pattern 'error CS\d+|Exception:|Scripts have compiler errors' -Quiet) -or
    -not (Select-String -LiteralPath $log -SimpleMatch 'STORY_ENTITY_PLAYABLE_OPERATIONS_PASSED' -Quiet)) {
    throw ('Story entity playable validation failed: ' + $log)
}
Write-Output ('Story entity playable validation passed: ' + $log)
