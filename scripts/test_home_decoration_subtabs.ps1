$ErrorActionPreference = 'Stop'
$decorationRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$decorationSources = Join-Path $decorationRoot 'unity/Assets/Game/Runtime/Official/HomeDecorationUI'
# Preserve the official unassigned initialization flag and serialized string.
# Add-Type treats CS0649 as an error unless this diagnostic is excluded.
Add-Type -CompilerOptions @('/nowarn:0649') -Path @(
    (Join-Path $decorationSources 'HomeSkinSubTabItem.cs'),
    (Join-Path $decorationSources 'HomeSkinMainTabItem.cs'),
    (Join-Path $decorationSources 'HomeSkinType.cs'),
    (Join-Path $decorationSources 'HomeSkinFurnitureSubTabItem.cs'),
    (Join-Path $decorationSources 'HomeSkinThemeSubTabItem.cs'),
    (Join-Path $decorationSources 'HomeSkinEnvironmentSubTabItem.cs'),
    (Join-Path $decorationSources 'HomeDecorationLanguage.cs'),
    (Join-Path $decorationSources 'HomeDecorationItemType.cs'),
    (Join-Path $decorationSources 'IHomeDecorationSubTabServices.cs'),
    (Join-Path $decorationSources 'IHomeDecorationItemServices.cs'),
    (Join-Path $decorationRoot 'unity/Assets/Game/Runtime/Official/HomeUI/EFurniture.cs'),
    (Join-Path $decorationRoot 'unity/Assets/Game/Runtime/Official/HomeHudUI/FunctionType.cs'),
    (Join-Path $decorationRoot 'unity/Assets/Game/Runtime/Official/HomeEntityCreation/HomeThemeType.cs'),
    (Join-Path $decorationRoot 'unity/Assets/Game/Runtime/Official/HomeEntityCreation/HomeEnvironmentType.cs'),
    (Join-Path $PSScriptRoot 'fixtures/home_decoration_subtab_validation.cs')
)
Write-Output ('HOME_DECORATION_SUBTAB_RULES_PASSED checks=' + [HomeDecorationSubTabChecks]::Run())
