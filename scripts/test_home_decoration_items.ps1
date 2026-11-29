$ErrorActionPreference = 'Stop'
$decorationRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$decorationSources = Join-Path $decorationRoot 'unity/Assets/Game/Runtime/Official/HomeDecorationUI'
Add-Type -Path @(
    (Join-Path $decorationSources 'HomeSkinItem.cs'),
    (Join-Path $decorationSources 'HomeSkinItemInfo.cs'),
    (Join-Path $decorationSources 'IHomeDecorationItemServices.cs'),
    (Join-Path $PSScriptRoot 'fixtures/home_decoration_item_validation.cs')
)
Write-Output ('HOME_DECORATION_ITEM_RULES_PASSED checks=' + [HomeDecorationItemChecks]::Run())
