param([switch]$RecordedHistory)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'combat_sources.ps1')
$root=Split-Path -Parent $PSScriptRoot
$proof=Get-Content (Join-Path $root 'assets/reference/battle-rules/return-strike-source-manifest.json') -Raw|ConvertFrom-Json
$entries=@($proof.original_code)+@($proof.original_assemblies)+@($proof.verifier)+@($proof.configuration.runtime_source_manifests)+@($proof.runtime_inputs)+@($proof.native_inputs)
if($RecordedHistory){
    & python -B (Join-Path $PSScriptRoot 'verify_recorded_skill_module.py') --module return-strike
    if($LASTEXITCODE -ne 0){throw 'Retained return-strike identities did not verify.'}
    $entries=@()
}
foreach($entry in $entries) {
    if((Get-FileHash -LiteralPath (Join-Path $root $entry.path) -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.sha256) {
        throw "Return strike source identity changed: $($entry.path)"
    }
}
Add-Type -Path (@(Get-FightCombatSources)+(Join-Path $PSScriptRoot 'fixtures/battle_return_strike_harness.cs'))
$inputs=Join-Path $root 'unity/Assets/Official/Combat'
$sp=Get-Content (Join-Path $inputs 'skill-rules-source-manifest.json') -Raw|ConvertFrom-Json
$bp=Get-Content (Join-Path $inputs 'battle-rules-source-manifest.json') -Raw|ConvertFrom-Json
$rp=Get-Content (Join-Path $inputs 'rules-source-manifest.json') -Raw|ConvertFrom-Json
$catalog=[Zjcs.Combat.Official.FightOfficialCombatCatalog]::Load(
    [IO.File]::ReadAllText((Join-Path $inputs 'skill-rules.json')),$sp.output_sha256,$sp.manifest,
    [IO.File]::ReadAllText((Join-Path $inputs 'battle-rules.json')),$bp.output_sha256,$bp.manifest)
$rules=[IO.File]::ReadAllText((Join-Path $inputs 'rules.json'))
$formula=$catalog.CreateDamageFormula($rules,$rp.output_sha256,$rp.manifest)
$items=[Zjcs.Combat.Official.FightOfficialSkillItemCatalog]::Load($rules,$rp.output_sha256,$rp.manifest)
[BattleReturnStrikeHarness]::Run($catalog,$formula,$items)
