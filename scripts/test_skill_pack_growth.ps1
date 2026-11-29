param([Parameter(Mandatory)][int]$Item)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'combat_sources.ps1')
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
$root=Split-Path -Parent $PSScriptRoot
Invoke-ZjcsValidation -Name 'skill-pack-growth' -ScriptBlock {
    param($workspace)
    & python -B (Join-Path $PSScriptRoot 'prepare_skill_pack_growth_reference.py') --item $Item
    if($LASTEXITCODE -ne 0){throw 'Selected skill pack growth preparation failed.'}
    Add-Type -Path (@(Get-FightCombatSources)+(Join-Path $workspace 'first-promotion-growth-reference.cs')+
        (Join-Path $PSScriptRoot 'fixtures/first_promotion_growth_harness.cs'))
    $inputs=Join-Path $root 'unity/Assets/Official/Combat'
    $sp=Get-Content (Join-Path $inputs 'skill-rules-source-manifest.json') -Raw|ConvertFrom-Json
    $bp=Get-Content (Join-Path $inputs 'battle-rules-source-manifest.json') -Raw|ConvertFrom-Json
    $catalog=[Zjcs.Combat.Official.FightOfficialCombatCatalog]::Load(
        [IO.File]::ReadAllText((Join-Path $inputs 'skill-rules.json')),$sp.output_sha256,$sp.manifest,
        [IO.File]::ReadAllText((Join-Path $inputs 'battle-rules.json')),$bp.output_sha256,$bp.manifest)
    $pack=Join-Path $root "unity/Assets/Game/Resources/Combat/SkillRules/$Item.json"
    $proof=Get-Content ($pack -replace '\.json$','-source-manifest.json') -Raw|ConvertFrom-Json
    $data=Get-Content $pack -Raw|ConvertFrom-Json
    $otherEntity=@(10610,10500,10600)|Where-Object { $_.ToString() -notin $data.entities.PSObject.Properties.Name }|Select-Object -First 1
    if (-not $otherEntity) { throw 'Select an untouched skill for the numeric isolation check.' }
    $otherBefore=$catalog.CalculateSkillProps($otherEntity,17,200,26)
    $catalog.ApplySkillRulePack([IO.File]::ReadAllText($pack),$proof.output_sha256,$proof.manifest)
    $otherAfter=$catalog.CalculateSkillProps($otherEntity,17,200,26)
    if ($otherBefore.Count -ne $otherAfter.Count) { throw 'The pack changed another skill cultivation source.' }
    foreach ($entry in $otherBefore.GetEnumerator()) {
        if (-not $otherAfter.ContainsKey($entry.Key) -or $otherAfter[$entry.Key] -ne $entry.Value) {
            throw 'The pack changed another skill cultivation value.'
        }
    }
    [FirstPromotionGrowthHarness]::Run([IO.File]::ReadAllText((Join-Path $workspace 'first-promotion-growth-input.json')),$catalog)
}
