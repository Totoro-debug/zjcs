$ErrorActionPreference = 'Stop'
$languageGraphicRoot = Split-Path -Parent $PSScriptRoot
$languageGraphicSources = @(
    'unity/Assets/Game/Runtime/Official/WorldUI/WorldMultiLanguageUI.cs',
    'unity/Assets/Game/Runtime/Official/WorldUI/WorldMultiLanguageImage.cs',
    'unity/Assets/Game/Runtime/Official/WorldUI/WorldMultiLanguageUIMesh.cs',
    'unity/Assets/Game/Runtime/Official/WorldUI/WorldLanguageImagePathUtils.cs',
    'unity/Assets/Game/Runtime/Official/WorldUI/WorldLanguageGraphicBindings.cs',
    'unity/Assets/Game/Runtime/Official/WorldUI/WorldMultiLanguageSpriteRenderer.cs',
    'unity/Assets/Game/Runtime/Official/World/NativeLabelUI/Framework/LanguageType.cs',
    'scripts/fixtures/world_language_graphics_validation.cs'
)
Add-Type -Path @($languageGraphicSources | ForEach-Object { Join-Path $languageGraphicRoot $_ }) -CompilerOptions '/nowarn:0649'
Write-Output ([LanguageGraphicsChecks]::Run())
