param([switch]$RecordedHistory, [string]$SourceRoot = '')
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'combat_sources.ps1')
if(-not $env:ZJCS_VALIDATION_DIR) { throw 'Set ZJCS_VALIDATION_DIR to this session workspace.' }
$root=Split-Path -Parent $PSScriptRoot
$proof=Get-Content (Join-Path $root 'assets/reference/battle-rules/element-harmony-source-manifest.json') -Raw|ConvertFrom-Json
$codeEntries=@($proof.official_code)
if($RecordedHistory) {
    & python -B (Join-Path $PSScriptRoot 'verify_first_promotion_skill_sources.py') --recorded-history
    if($LASTEXITCODE -ne 0){throw 'Retained first/second-promotion configuration identities did not verify.'}
    $codeEntries=@()
    Write-Output 'Reused retained Element Harmony source conclusions; old source code was not re-decompiled.'
}
foreach($entry in $codeEntries+@($proof.runtime_inputs)+@($proof.generator)) {
    if((Get-FileHash -LiteralPath (Join-Path $root $entry.path) -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.sha256) {
        throw "Element harmony source identity changed: $($entry.path)"
    }
}
if(-not $SourceRoot){$SourceRoot=$root}
$SourceRoot=(Get-Item -LiteralPath $SourceRoot).FullName
$inputs=Join-Path $SourceRoot 'unity/Assets/Official/Combat'
Add-Type -Path (@(Get-FightCombatSources -SourceRoot $SourceRoot)+(Join-Path $PSScriptRoot 'fixtures/battle_element_harmony_harness.cs'))
$sp=Get-Content (Join-Path $inputs 'skill-rules-source-manifest.json') -Raw|ConvertFrom-Json
$bp=Get-Content (Join-Path $inputs 'battle-rules-source-manifest.json') -Raw|ConvertFrom-Json
$rp=Get-Content (Join-Path $inputs 'rules-source-manifest.json') -Raw|ConvertFrom-Json
$catalog=[Zjcs.Combat.Official.FightOfficialCombatCatalog]::Load(
    [IO.File]::ReadAllText((Join-Path $inputs 'skill-rules.json')),$sp.output_sha256,$sp.manifest,
    [IO.File]::ReadAllText((Join-Path $inputs 'battle-rules.json')),$bp.output_sha256,$bp.manifest)
$rules=[IO.File]::ReadAllText((Join-Path $inputs 'rules.json'))
$formula=$catalog.CreateDamageFormula($rules,$rp.output_sha256,$rp.manifest)
$items=[Zjcs.Combat.Official.FightOfficialSkillItemCatalog]::Load($rules,$rp.output_sha256,$rp.manifest)
[BattleElementHarmonyHarness]::Run($catalog,$formula,$items)
