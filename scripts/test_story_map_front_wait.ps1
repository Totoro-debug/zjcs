$ErrorActionPreference = 'Stop'
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
Add-Type -Path @(
    (Join-Path $repository 'unity/Assets/Game/Runtime/Offline/Story/StoryMapFrontWait.cs'),
    (Join-Path $PSScriptRoot 'fixtures/story_map_front_wait_validation.cs')
)
[StoryMapFrontWaitValidation]::Check()
Write-Output 'STORY_MAP_FRONT_WAIT_PASSED'
