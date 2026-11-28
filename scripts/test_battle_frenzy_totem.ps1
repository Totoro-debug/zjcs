$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'combat_sources.ps1')
$taskRoot = Split-Path -Parent $PSScriptRoot
$taskInputs = Join-Path $taskRoot 'unity/Assets/Official/Combat'
Add-Type -Path (@(Get-FightCombatSources) + (Join-Path $PSScriptRoot 'fixtures/battle_frenzy_totem_harness.cs'))
$taskSkillSource = Get-Content (Join-Path $taskInputs 'skill-rules-source-manifest.json') -Raw | ConvertFrom-Json
$taskBattleSource = Get-Content (Join-Path $taskInputs 'battle-rules-source-manifest.json') -Raw | ConvertFrom-Json
$taskRuleSource = Get-Content (Join-Path $taskInputs 'rules-source-manifest.json') -Raw | ConvertFrom-Json
$taskCatalog = [Zjcs.Combat.Official.FightOfficialCombatCatalog]::Load(
    [IO.File]::ReadAllText((Join-Path $taskInputs 'skill-rules.json')), $taskSkillSource.output_sha256, $taskSkillSource.manifest,
    [IO.File]::ReadAllText((Join-Path $taskInputs 'battle-rules.json')), $taskBattleSource.output_sha256, $taskBattleSource.manifest)
$taskRules = [IO.File]::ReadAllText((Join-Path $taskInputs 'rules.json'))
$taskFormula = $taskCatalog.CreateDamageFormula($taskRules, $taskRuleSource.output_sha256, $taskRuleSource.manifest)
$taskItems = [Zjcs.Combat.Official.FightOfficialSkillItemCatalog]::Load($taskRules, $taskRuleSource.output_sha256, $taskRuleSource.manifest)
$taskPack = Join-Path $taskRoot 'unity/Assets/Game/Resources/Combat/SkillRules/10080.json'
$taskSource = Get-Content ($taskPack -replace '\.json$', '-source-manifest.json') -Raw | ConvertFrom-Json
$taskEmptyProperties = [Collections.Generic.Dictionary[int,long]]::new()
$taskHistorical = $taskCatalog.CalculateSummonInheritance(3196,20,7,26,$taskEmptyProperties)
$taskWaterPack = Join-Path $taskRoot 'unity/Assets/Game/Resources/Combat/SkillRules/10071.json'
$taskWaterSource = Get-Content ($taskWaterPack -replace '\.json$', '-source-manifest.json') -Raw | ConvertFrom-Json
$taskCatalog.ApplySkillRulePack([IO.File]::ReadAllText($taskWaterPack), $taskWaterSource.output_sha256, $taskWaterSource.manifest)
$taskWaterBefore = $taskCatalog.CalculateSummonInheritance(3184,20,7,26,$taskEmptyProperties)
$taskCatalog.ApplySkillRulePack([IO.File]::ReadAllText($taskPack), $taskSource.output_sha256, $taskSource.manifest)
$taskWaterAfter = $taskCatalog.CalculateSummonInheritance(3184,20,7,26,$taskEmptyProperties)
foreach ($taskProperty in $taskWaterBefore.Fixed.GetEnumerator()) {
    if ($taskWaterAfter.Fixed[$taskProperty.Key] -ne $taskProperty.Value) { throw 'Totem inheritance replaced the current Water Spirit curve.' }
}
$taskUnchanged = $taskCatalog.CalculateSummonInheritance(3196,20,7,26,$taskEmptyProperties)
if ($taskHistorical.Fixed.Count -ne $taskUnchanged.Fixed.Count) { throw 'Scoped totem inheritance changed another summon.' }
foreach ($taskProperty in $taskHistorical.Fixed.GetEnumerator()) {
    if ($taskUnchanged.Fixed[$taskProperty.Key] -ne $taskProperty.Value) { throw 'Scoped totem inheritance changed the historical Rock Emperor curve.' }
}
$taskIndex = Get-Content (Join-Path $taskRoot 'unity/Assets/Game/Resources/Combat/skill-rule-packs.json') -Raw | ConvertFrom-Json
if ('Combat/SkillRules/10080' -notin $taskIndex.resources) { throw 'Frenzy Totem is absent from the production rule-pack index.' }
foreach ($taskResource in $taskIndex.resources | Where-Object { $_ -notin @('Combat/SkillRules/10071','Combat/SkillRules/10080') }) {
    $taskAdditional = Join-Path $taskRoot ("unity/Assets/Game/Resources/$taskResource.json")
    $taskAdditionalSource = Get-Content ($taskAdditional -replace '\.json$', '-source-manifest.json') -Raw | ConvertFrom-Json
    $taskCatalog.ApplySkillRulePack([IO.File]::ReadAllText($taskAdditional), $taskAdditionalSource.output_sha256, $taskAdditionalSource.manifest)
}
[BattleFrenzyTotemHarness]::Run($taskCatalog, $taskItems, $taskFormula)
