$ErrorActionPreference = 'Stop'
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$proof = Get-Content -LiteralPath (Join-Path $repository 'assets/reference/character-creation/random-name-source-manifest.json') -Raw -Encoding utf8 | ConvertFrom-Json
$selected = Get-Content -LiteralPath (Join-Path $repository 'official-source.json') -Raw -Encoding utf8 | ConvertFrom-Json
if ($proof.manifest -ne $selected.active) { throw 'The random-name evidence uses a different official source.' }
foreach ($group in @($proof.sources, $proof.outputs)) {
    foreach ($entry in $group.PSObject.Properties) {
        $actual = (Get-FileHash -LiteralPath (Join-Path $repository $entry.Name) -Algorithm SHA256).Hash.ToLowerInvariant()
        if ($actual -ne $entry.Value) { throw ('Random-name evidence no longer matches: ' + $entry.Name) }
    }
}
$rule = Join-Path $repository 'unity/Assets/Game/Runtime/Official/CreationNames/RandomNameRules.cs'
$fixture = Join-Path $PSScriptRoot 'fixtures/creation_random_name_validation.cs'
Add-Type -Path @($rule, $fixture)
$payload = Get-Content -LiteralPath (Join-Path $repository 'unity/Assets/Game/Resources/CharacterCreation/random-names.json') -Raw -Encoding utf8 | ConvertFrom-Json
$rows = [Zjcs.Official.CreationNames.RandomNameInfo[]]@($payload.Rows | ForEach-Object {
    $row = [Zjcs.Official.CreationNames.RandomNameInfo]::new()
    $row.Id=$_.Id; $row.Group=$_.Group; $row.UseTypes=$_.UseTypes; $row.PosType=$_.PosType; $row.Text=$_.Text
    $row
})
[CreationRandomNameValidation]::Run($rows)
Write-Output 'CREATION_RANDOM_NAMES_PASSED: group weights, boundaries, missing positions, sex separation and current official fragments.'
