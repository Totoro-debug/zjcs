. (Join-Path $PSScriptRoot 'combat_sources.ps1')
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Add-Type -Path (Get-FightCombatSources)

function Assert-Hp($condition, $message) { if (-not $condition) { throw $message } }
function Read-Text($path) { [IO.File]::ReadAllText((Join-Path $root $path)) }
function Hash-Text($text) {
    ([BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash(
        [Text.Encoding]::UTF8.GetBytes($text))) -replace '-', '').ToLowerInvariant()
}

$skillJson = Read-Text 'unity/Assets/Official/Combat/skill-rules.json'
$battleJson = Read-Text 'unity/Assets/Official/Combat/battle-rules.json'
$sourceVersion = (Read-Text 'unity/Assets/Official/Combat/battle-rules-source-manifest.json' |
    ConvertFrom-Json).manifest
$catalog = [Zjcs.Combat.Official.FightOfficialCombatCatalog]::Load(
    $skillJson, (Hash-Text $skillJson), $sourceVersion,
    $battleJson, (Hash-Text $battleJson), $sourceVersion)

function Unit($id, $hp, $characterType = 1) {
    $u = [Zjcs.Combat.Official.FightBattleUnitState]::new()
    $u.Id = $id; $u.Hp = $hp; $u.MaxHp = 100; $u.CharacterType = $characterType
    $u.Targetable = $true; $u.SkillState = [Zjcs.Combat.Official.FightSkillAgentState]::new()
    return $u
}

# 60410 is the shipped death threshold status: at HP <= 2 it applies 60413.
$death = $catalog.CreateStatus(60410, 1, 1, 1)
$owner = Unit 1 1
$owner.Statuses.Add($death)
$units = [Collections.Generic.List[Zjcs.Combat.Official.FightBattleUnitState]]::new()
$units.Add($owner)
$rng = [Zjcs.Combat.Official.FightRandomStream]::new(17)
[void][Zjcs.Combat.Official.FightStatusTriggerRuntime]::Apply($owner, $catalog, $false,
    $null, $rng, $null, $units)
Assert-Hp ($owner.Statuses.ClassId -contains 60413) 'HP-less-than status trigger did not apply 60413.'

# 60600 exposes the same death threshold through a configured skill invocation.
$skillStatus = $catalog.CreateStatus(60600, 1, 1, 2)
$owner.Statuses.Clear(); $owner.Statuses.Add($skillStatus)
$invocations = [Collections.Generic.List[Zjcs.Combat.Official.FightBattleStatusSkillInvocation]]::new()
[void][Zjcs.Combat.Official.FightStatusTriggerRuntime]::Apply($owner, $catalog, $false,
    $null, [Zjcs.Combat.Official.FightRandomStream]::new(17), $null, $units, $invocations)
Assert-Hp ($invocations.Count -eq 1 -and $invocations[0].Trigger.EntityId -eq 60601) `
    'HP-less-than configured skill invocation was not collected.'

$owner.Hp = 0
$skillStatus.HpLessThanTriggeredCount = 0
$invocations.Clear()
[void][Zjcs.Combat.Official.FightStatusTriggerRuntime]::Apply($owner, $catalog, $false,
    $null, [Zjcs.Combat.Official.FightRandomStream]::new(17), $null, $units, $invocations)
Assert-Hp ($invocations.Count -eq 1 -and $invocations[0].AllowDeadSource) `
    'IsInvokeOnDie did not preserve a dead-source skill invocation.'
$owner.Hp = 1

# Target HP-limit listeners run on fatal hit settlement, rather than a generic
# low-HP sweep. Preserve the real 60050 -> 60051 response and the nonfatal boundary.
$limitStatus = $catalog.CreateStatus(60050, 1, 1, 3)
$owner.Statuses.Clear(); $owner.Statuses.Add($limitStatus)
$invocations.Clear()
[void][Zjcs.Combat.Official.FightStatusTriggerRuntime]::Apply($owner, $catalog, $false,
    $null, [Zjcs.Combat.Official.FightRandomStream]::new(17), $null, $units, $invocations)
Assert-Hp ($invocations.Count -eq 0 -and $limitStatus.HpLimitTriggeredCount -eq 0) `
    'A low-HP sweep consumed a target fatal-hit listener.'
$hpFormula = [Zjcs.Combat.Official.FightDamageFormula]::new(
    [Zjcs.Combat.Official.FightDamagePropertySchema]::new(),
    [Zjcs.Combat.Official.FightDamageFormulaConfig]::new())
$hpHitExecutor = [Zjcs.Combat.Official.FightBattleHitExecutor]::new(
    $hpFormula, [Zjcs.Combat.Official.FightDamageSettlement]::new())
$hpAttacker = Unit 42 100
$hpSkill = [Zjcs.Combat.Official.FightBattleSkillDefinition]@{ EntityId=999903; CanTriggerChild=$true }
$hpHit = [Zjcs.Combat.Official.FightBattleHitDefinition]@{
    EntityId=999904; DamageType=8; ActionType=1; HasCustomDamage=$true; CustomDamage=9 }
$owner.Hp = 10
$hpResult = $hpHitExecutor.Apply([Zjcs.Combat.Official.FightRandomStream]::new(17),
    1, $hpAttacker, $owner, $hpSkill, $hpHit, 1, $false)
[void][Zjcs.Combat.Official.FightStatusTriggerRuntime]::Apply($owner, $catalog, $false,
    $null, [Zjcs.Combat.Official.FightRandomStream]::new(17), $null, $units, $invocations)
Assert-Hp ($owner.Hp -eq 1 -and $null -eq $hpResult.FatalPrevention -and $invocations.Count -eq 0 `
    -and $limitStatus.HpLimitTriggeredCount -eq 0) 'A nonfatal hit to the lower bound consumed fatal prevention.'
$hpHit.CustomDamage = 1
$hpResult = $hpHitExecutor.Apply([Zjcs.Combat.Official.FightRandomStream]::new(17),
    2, $hpAttacker, $owner, $hpSkill, $hpHit, 1, $false)
Assert-Hp ($owner.Hp -eq 1 -and $hpResult.FatalPrevention -eq $limitStatus `
    -and $limitStatus.HpLimitTriggeredCount -eq 1 -and -not $hpResult.Settlement.KilledTarget) `
    'A fatal hit did not preserve the configured lower HP bound.'
$hpResponses = [Zjcs.Combat.Official.FightStatusTriggerRuntime].GetMethod('ApplyHpLimitResponses',
    [Reflection.BindingFlags]'Static,NonPublic')
$null = $hpResponses.Invoke($null, @($owner, $limitStatus, $catalog, $units,
    [Zjcs.Combat.Official.FightRandomStream]::new(17), $invocations))
Assert-Hp ($invocations.Count -eq 1 -and $invocations[0].Trigger.EntityId -eq 60051) `
    'HP-limit configured skill invocation was not collected.'

function Invoke-FatalThreshold($status, $responses) {
    $owner.Hp = [Math]::Max(1, $status.HpLimitLowerLimit + 1)
    $fatalHit = [Zjcs.Combat.Official.FightBattleHitDefinition]@{
        EntityId=999905; DamageType=8; ActionType=1; HasCustomDamage=$true; CustomDamage=$owner.Hp }
    $fatalResult = $hpHitExecutor.Apply([Zjcs.Combat.Official.FightRandomStream]::new(17),
        3, $hpAttacker, $owner, $hpSkill, $fatalHit, 1, $false)
    Assert-Hp ($fatalResult.FatalPrevention -eq $status -and $status.HpLimitTriggeredCount -eq 1) `
        'The configured target HP limit did not run through fatal hit settlement.'
    $null = $hpResponses.Invoke($null, @($owner, $status, $catalog, $units,
        [Zjcs.Combat.Official.FightRandomStream]::new(17), $responses))
}

# 25296 exercises ApplyByAroundUnitCount: its configured grid-item neighbour 3051
# is discovered from the owner position and contributes one configured skill invocation.
$around = $catalog.CreateStatus(25296, 1, 1, 4)
$aroundTarget = Unit 9 100 6
$aroundTarget.MonsterId = 3051; $aroundTarget.X = 1; $aroundTarget.Y = 0
$units.Clear(); $units.Add($owner); $units.Add($aroundTarget)
$owner.Statuses.Clear(); $owner.Statuses.Add($around)
$invocations.Clear()
Invoke-FatalThreshold $around $invocations
Assert-Hp ($invocations.Count -eq 2 -and ($invocations.Trigger.EntityId -contains 13548) `
    -and $invocations[0].SourceUnitId -eq $owner.Id) `
    'ApplyByAroundUnitCount did not execute its configured neighbour skill.'

# 25030 requires the specialized all-end context exercised by the ripple-impact
# battle suite; an ordinary actor skill-end sweep must not manufacture that event.
$actionEnd = $catalog.CreateStatus(25030, 1, 1, 5)
$owner.Statuses.Clear(); $owner.Statuses.Add($actionEnd)
$actionSkill = [Zjcs.Combat.Official.FightBattleSkillDefinition]@{
    EntityId = 999901; ActionType = 60; Rank = 1; Level = 1; SubRank = 0; CanTriggerChild = $true
}
$actionInvocations = [Collections.Generic.List[Zjcs.Combat.Official.FightBattleStatusSkillInvocation]]::new()
$actionApplied = [Zjcs.Combat.Official.FightStatusTriggerRuntime]::ApplySkillEndStatuses(
    $owner, $actionSkill, $units, $catalog,
    [Zjcs.Combat.Official.FightRandomStream]::new(17), $actionInvocations)
Assert-Hp ($actionApplied -eq 0 -and $actionInvocations.Count -eq 0) `
    'A generic skill-end sweep duplicated the specialized 25030 all-end response.'
$actionInvocations.Clear()
$actionSkill.ActionType = 1
[void][Zjcs.Combat.Official.FightStatusTriggerRuntime]::ApplySkillEndStatuses(
    $owner, $actionSkill, $units, $catalog,
    [Zjcs.Combat.Official.FightRandomStream]::new(17), $actionInvocations)
Assert-Hp ($actionInvocations.Count -eq 0) `
    'ActionEnd ignored its configured action-type filter.'
$unsupportedActionEnd = $catalog.CreateStatus(25144, 1, 1, 6)
Assert-Hp (-not $unsupportedActionEnd.ActionEndRulesSupported) `
    'ActionEnd accepted a trigger with unsupported custom damage parameters.'

# 24148 triggers its action-start skill for the configured action type.
$actionStart = $catalog.CreateStatus(24148, 1, 1, 6)
$owner.Statuses.Clear(); $owner.Statuses.Add($actionStart)
$actionStartSkill = [Zjcs.Combat.Official.FightBattleSkillDefinition]@{
    EntityId = 999902; ActionType = 1; Rank = 1; Level = 1; SubRank = 0; CanTriggerChild = $true
}
$actionStartInvocations = [Zjcs.Combat.Official.FightStatusTriggerRuntime]::CollectActionStartSkills(
    $owner, $actionStartSkill, $units, [Zjcs.Combat.Official.FightRandomStream]::new(17))
Assert-Hp ($actionStart.ActionStartRulesSupported -and $actionStartInvocations.Count -eq 1 `
    -and $actionStartInvocations[0].Trigger.EntityId -eq 13498 `
    -and $actionStartInvocations[0].SourceUnitId -eq $owner.Id `
    -and $actionStartInvocations[0].TargetUnitId -eq $owner.Id) `
    'ActionStart did not collect its configured skill invocation.'

# MoveNear triggers collect range targets at start and after movement.
$nearSource = Unit 20 100
$nearTarget = Unit 21 100 1
$nearSource.X = 0; $nearSource.Y = 0; $nearSource.Side = 0
$nearTarget.X = 1; $nearTarget.Y = 0; $nearTarget.Side = 1
$nearStatus = $catalog.CreateStatus(12353, $nearSource.Id, $nearSource.Id, 1)
$nearSource.Statuses.Add($nearStatus)
$nearUnits = [Collections.Generic.List[Zjcs.Combat.Official.FightBattleUnitState]]::new()
$nearUnits.Add($nearSource); $nearUnits.Add($nearTarget)
$nearInvocations = [Zjcs.Combat.Official.FightStatusTriggerRuntime]::CollectMoveNearSkills(
        $nearSource, $nearUnits,
        [Zjcs.Combat.Official.FightStatusTriggerRuntime]::MoveNearEventStart,
        $null, [Zjcs.Combat.Official.FightRandomStream]::new(17))
Assert-Hp ($nearInvocations.Count -eq 1 -and $nearInvocations[0].Trigger.EntityId -eq 12570 `
    -and $nearInvocations[0].SourceUnitId -eq $nearTarget.Id `
    -and $nearInvocations[0].TargetUnitId -eq $nearSource.Id) `
    'MoveNear start trigger did not preserve its configured range source and target.'
$nearInvocations = [Zjcs.Combat.Official.FightStatusTriggerRuntime]::CollectMoveNearSkills(
        $nearSource, $nearUnits,
        [Zjcs.Combat.Official.FightStatusTriggerRuntime]::MoveNearEventStart,
        $null, [Zjcs.Combat.Official.FightRandomStream]::new(17))
Assert-Hp ($nearInvocations.Count -eq 0) 'MoveNear start trigger ignored its one-shot guard.'

$nearEnter = $catalog.CreateStatus(12353, $nearSource.Id, $nearSource.Id, 2)
$nearSource.Statuses.Clear(); $nearSource.Statuses.Add($nearEnter)
$nearTarget.X = 1; $nearTarget.Y = 0
$nearMovement = [Zjcs.Combat.Official.FightBattleMovementEvent]@{
    UnitId = $nearTarget.Id; Path = [Collections.Generic.List[Zjcs.Combat.Official.FightGridPoint]]@(
         [Zjcs.Combat.Official.FightGridPoint]@{ X = 3; Y = 0 },
        [Zjcs.Combat.Official.FightGridPoint]@{ X = 1; Y = 0 })
}
$nearInvocations = [Zjcs.Combat.Official.FightStatusTriggerRuntime]::CollectMoveNearSkills(
    $nearSource, $nearUnits,
    [Zjcs.Combat.Official.FightStatusTriggerRuntime]::MoveNearEventEnterRange,
    $nearMovement, [Zjcs.Combat.Official.FightRandomStream]::new(17))
Assert-Hp ($nearInvocations.Count -eq 1 -and $nearInvocations[0].Trigger.EntityId -eq 12570) `
    'MoveNear enter-range trigger did not detect the outside-to-inside transition.'

# MoveRange applies and removes the configured aura status as a target crosses its range.
$rangeSource = Unit 30 100
$rangeTarget = Unit 31 100
$rangeSource.X = 0; $rangeSource.Y = 0; $rangeSource.Side = 0
$rangeTarget.X = 1; $rangeTarget.Y = 0; $rangeTarget.Side = 0
$rangeStatus = $catalog.CreateStatus(24063, $rangeSource.Id, $rangeSource.Id, 1, 10500, 10000)
$rangeSource.Statuses.Add($rangeStatus)
$rangeUnits = [Collections.Generic.List[Zjcs.Combat.Official.FightBattleUnitState]]::new()
$rangeUnits.Add($rangeSource); $rangeUnits.Add($rangeTarget)
$rangeRandom = [Zjcs.Combat.Official.FightRandomStream]::new(17)
$rangeApplied = [Zjcs.Combat.Official.FightStatusTriggerRuntime]::ApplyMoveRange(
    $rangeSource, $rangeUnits, $catalog, $rangeRandom, $false)
Assert-Hp ($rangeApplied -eq 1 -and ($rangeTarget.Statuses | Where-Object ClassId -eq 24033).Count -eq 1) `
    'MoveRange did not apply its configured in-range status.'
$rangeTarget.X = 8
[void][Zjcs.Combat.Official.FightStatusTriggerRuntime]::ApplyMoveRange(
    $rangeSource, $rangeUnits, $catalog, $rangeRandom, $false)
Assert-Hp (($rangeTarget.Statuses | Where-Object ClassId -eq 24033).Count -eq 0) `
    'MoveRange did not remove its configured status after leaving the range.'

# 25104 tracks the owner's summoned-unit count and removes the aura when none remain.
$summonOwner = Unit 40 100
$summonOwner.Statuses.Add($catalog.CreateStatus(25104, $summonOwner.Id, $summonOwner.Id, 1, 25104, 10591))
$summon = Unit 41 100 3
$summon.MasterId = $summonOwner.Id
$summonUnits = [Collections.Generic.List[Zjcs.Combat.Official.FightBattleUnitState]]::new()
$summonUnits.Add($summonOwner); $summonUnits.Add($summon)
$summonRandom = [Zjcs.Combat.Official.FightRandomStream]::new(17)
[void][Zjcs.Combat.Official.FightStatusTriggerRuntime]::ApplyRoleSummonCount(
    $summonOwner, $summonUnits, $catalog, $summonRandom)
Assert-Hp (($summonOwner.Statuses | Where-Object ClassId -eq 24133).Count -eq 1) `
    'RoleSummonCount did not apply its configured owner status.'
$summon.Hp = 0
[void][Zjcs.Combat.Official.FightStatusTriggerRuntime]::ApplyRoleSummonCount(
    $summonOwner, $summonUnits, $catalog, $summonRandom)
Assert-Hp (($summonOwner.Statuses | Where-Object ClassId -eq 24133).Count -eq 0) `
    'RoleSummonCount did not remove its owner status after summon loss.'

# 25105 reacts to a qualifying removed role and keeps the dead role as target position.
$roleDieOwner = Unit 50 100
$roleDieOwner.Statuses.Add($catalog.CreateStatus(25105, $roleDieOwner.Id, $roleDieOwner.Id, 1))
$roleDie = Unit 51 0 3
$roleDie.MasterId = $roleDieOwner.Id
$roleDie.Side = $roleDieOwner.Side
$roleDieUnits = [Collections.Generic.List[Zjcs.Combat.Official.FightBattleUnitState]]::new()
$roleDieUnits.Add($roleDieOwner); $roleDieUnits.Add($roleDie)
$roleDieInvocations = [Zjcs.Combat.Official.FightStatusTriggerRuntime]::CollectRoleDieSkills(
    $roleDie, $roleDieUnits, $catalog, [Zjcs.Combat.Official.FightRandomStream]::new(17))
Assert-Hp ($roleDieOwner.Statuses[0].RoleDieRulesSupported `
    -and $roleDieInvocations.Count -eq 1 `
    -and $roleDieInvocations[0].Trigger.EntityId -eq 12050 `
    -and $roleDieInvocations[0].TargetUnitId -eq $roleDieOwner.Id `
    -and $roleDieInvocations[0].TargetPositionUnitId -eq $roleDie.Id) `
    'RoleDie did not collect its configured death trigger.'

# KillSkill status and skill triggers use the killer as source and honor filters/counts.
$killStatus = $catalog.CreateStatus(25028, 1, 1, 7)
$defeated = Unit 10 0
$units.Clear(); $units.Add($owner); $units.Add($defeated)
$owner.Hp = 100
$owner.Statuses.Clear(); $owner.Statuses.Add($killStatus)
$killApplied = [Zjcs.Combat.Official.FightStatusTriggerRuntime]::ApplyKillSkills(
    $owner, $defeated, $null, $units, $catalog,
    [Zjcs.Combat.Official.FightRandomStream]::new(17))
Assert-Hp ($killApplied -eq 1 -and ($owner.Statuses.ClassId -contains 24220)) `
    'KillSkill did not apply its configured self status after a kill.'

$killSkillStatus = $catalog.CreateStatus(60590, 1, 1, 8)
$defeated.MonsterId = 3051
$owner.Statuses.Clear(); $owner.Statuses.Add($killSkillStatus)
$killInvocations = [Collections.Generic.List[Zjcs.Combat.Official.FightBattleStatusSkillInvocation]]::new()
$killApplied = [Zjcs.Combat.Official.FightStatusTriggerRuntime]::ApplyKillSkills(
    $owner, $defeated, $null, $units, $catalog,
    [Zjcs.Combat.Official.FightRandomStream]::new(17), $killInvocations)
Assert-Hp ($killApplied -eq 0 -and $killInvocations.Count -eq 0 `
    -and $killSkillStatus.KillSkillTriggeredCount -eq 0) `
    'KillSkill consumed a trigger for an excluded class ID.'
$defeated.MonsterId = 3052
$killApplied = [Zjcs.Combat.Official.FightStatusTriggerRuntime]::ApplyKillSkills(
    $owner, $defeated, $null, $units, $catalog,
    [Zjcs.Combat.Official.FightRandomStream]::new(17), $killInvocations)
Assert-Hp ($killApplied -eq 1 -and $killInvocations.Count -eq 1 `
    -and $killInvocations[0].Trigger.EntityId -eq 60591 `
    -and $killInvocations[0].SourceUnitId -eq $owner.Id `
    -and $killInvocations[0].TargetUnitId -eq $owner.Id) `
    'KillSkill did not collect its filtered skill invocation.'
$killInvocations.Clear()
[void][Zjcs.Combat.Official.FightStatusTriggerRuntime]::ApplyKillSkills(
    $owner, $defeated, $null, $units, $catalog,
    [Zjcs.Combat.Official.FightRandomStream]::new(17), $killInvocations)
Assert-Hp ($killInvocations.Count -eq 0) `
    'KillSkill ignored its configured maximum trigger count.'

$deathPositionStatus = $catalog.CreateStatus(25152, 1, 1, 9)
$owner.Statuses.Clear(); $owner.Statuses.Add($deathPositionStatus)
$killInvocations.Clear()
[void][Zjcs.Combat.Official.FightStatusTriggerRuntime]::ApplyKillSkills(
    $owner, $defeated, $null, $units, $catalog,
    [Zjcs.Combat.Official.FightRandomStream]::new(17), $killInvocations)
Assert-Hp ($killInvocations.Count -eq 1 `
    -and $killInvocations[0].Trigger.EntityId -eq 12450 `
    -and $killInvocations[0].TargetUnitId -eq $defeated.Id `
    -and $killInvocations[0].AllowDeadTarget) `
    'KillSkill did not preserve the configured death-position target.'

# 25067 removes its configured 24315 status when the HP condition is no longer met.
$notMeet = $catalog.CreateStatus(25067, 1, 1, 5, 25067, 14521, 5, 20, 1)
$units.Clear(); $units.Add($owner)
$owner.Hp = 30
$owner.Statuses.Clear(); $owner.Statuses.Add($notMeet)
[void][Zjcs.Combat.Official.FightStatusTriggerRuntime]::Apply($owner, $catalog, $false,
    $null, [Zjcs.Combat.Official.FightRandomStream]::new(17), $null, $units)
Assert-Hp ($owner.Statuses.ClassId -contains 24315) `
    'NotMeetRemoveStatus source did not apply its configured status.'
$owner.Hp = 100
[void][Zjcs.Combat.Official.FightStatusTriggerRuntime]::Apply($owner, $catalog, $false,
    $null, [Zjcs.Combat.Official.FightRandomStream]::new(17), $null, $units)
Assert-Hp (-not ($owner.Statuses.ClassId -contains 24315)) `
    'NotMeetRemoveStatus did not remove its configured status after the condition cleared.'

# A condition clears only its own contribution, including after checkpoint restoration.
foreach ($restore in $false, $true) {
    $owner.Hp = 30; $owner.Statuses.Clear()
    $notMeet = $catalog.CreateStatus(25067, 1, 1, 5, 25067, 14521, 5, 20, 1)
    $notMeet.Origin = [Zjcs.Combat.Official.FightBattleStatusOrigin]@{
        IsSet=$true; UnitId=1; EntityKind=1; EntityId=8801; SkillItemId=14521; SkillEntityId=25067 }
    $owner.Statuses.Add($notMeet)
    foreach ($kind in 'equipment','creator','skill','unknown') {
        $other = $catalog.CreateStatus(24315, 1, 1, (100 + $owner.Statuses.Count), 25067, 14521, 5, 20, 1)
        $other.Origin = $notMeet.Origin.Copy()
        if ($kind -eq 'equipment') { $other.Origin.EntityId = 8802 }
        if ($kind -eq 'creator') { $other.Origin.UnitId = 2 }
        if ($kind -eq 'skill') { $other.Origin.SkillItemId = 14522 }
        if ($kind -eq 'unknown') {
            $other.Origin = $null; $other.RootSkillId = 0; $other.ApplyingSkillItemId = 0
        }
        $other.StackCount = 7; $other.RoundStartTriggeredCount = 3
        $owner.Statuses.Add($other)
    }
    [void][Zjcs.Combat.Official.FightStatusTriggerRuntime]::Apply($owner, $catalog, $false,
        $null, [Zjcs.Combat.Official.FightRandomStream]::new(17), $null, $units)
    Assert-Hp (@($owner.Statuses | Where-Object ClassId -eq 24315).Count -eq 5) 'Low HP merged independent contributions.'
    $cp = [Zjcs.Combat.Official.FightBattleCheckpoint]::new()
    $owner.Turn.Id = $owner.Id; $owner.Turn.MasterId = $owner.MasterId; $owner.Turn.Hp = $owner.Hp
    $cp.StageId = 1; $cp.MaxRound = 12; $cp.RandomSeed = 17; $cp.Units.Add($owner)
    if ($restore) {
        $cp = [Zjcs.Combat.Official.FightBattleCheckpointSerializer]::Load(
            [Zjcs.Combat.Official.FightBattleCheckpointSerializer]::Save($cp))
        $owner = $cp.Units[0]; $units.Clear(); $units.Add($owner)
    }
    $foreign = @($owner.Statuses | Where-Object { $_.ClassId -eq 24315 -and $_.StackCount -eq 7 })
    $owner.Hp = 100
    [void][Zjcs.Combat.Official.FightStatusTriggerRuntime]::Apply($owner, $catalog, $false,
        $null, [Zjcs.Combat.Official.FightRandomStream]::new(17), $null, $units)
    Assert-Hp (@($owner.Statuses | Where-Object ClassId -eq 24315).Count -eq 4 `
        -and @($foreign | Where-Object { $owner.Statuses.Contains($_) -and $_.StackCount -eq 7 -and $_.RoundStartTriggeredCount -eq 3 }).Count -eq 4) `
        'Condition cleanup erased another equipment, creator, skill or unknown contribution.'
}

# 24202 skips its start check while an official ActionType 70 forbidden status exists.
$forbiddenSource = $catalog.CreateStatus(24202, 1, 1, 6)
$forbidden = $catalog.CreateStatus(24003, 1, 1, 7)
$owner.Hp = 30
$owner.Statuses.Clear(); $owner.Statuses.Add($forbiddenSource); $owner.Statuses.Add($forbidden)
$invocations.Clear()
[void][Zjcs.Combat.Official.FightStatusTriggerRuntime]::Apply($owner, $catalog, $true,
    $null, [Zjcs.Combat.Official.FightRandomStream]::new(17), $null, $units, $invocations)
Assert-Hp ($invocations.Count -eq 0 -and ($owner.Statuses.ClassId -contains 24202)) `
    'IsCheckExsitForbidden did not suppress the forbidden start check.'
$owner.Statuses.Remove($forbidden)
$invocations.Clear()
[void][Zjcs.Combat.Official.FightStatusTriggerRuntime]::Apply($owner, $catalog, $true,
    $null, [Zjcs.Combat.Official.FightRandomStream]::new(17), $null, $units, $invocations)
Assert-Hp ($invocations.Count -eq 1 -and $invocations[0].Trigger.EntityId -eq 10170 `
    -and -not ($owner.Statuses.ClassId -contains 24202)) `
    'IsCheckExsitForbidden did not resume the configured skill after the forbidden status ended.'

$cooldown = $catalog.CreateStatus(25065, 1, 1, 5)
$owner.Hp = 1
$owner.Statuses.Clear(); $owner.Statuses.Add($cooldown)
$owner.SkillState.Slots.Add([Zjcs.Combat.Official.FightSkillSlotState]@{
    Slot = 0; Cooldown = 5; LastRound = 0
})
Invoke-FatalThreshold $cooldown $invocations
Assert-Hp ($owner.SkillState.Slots[0].LastRound -eq -2) `
    'HP-limit ChangeSkillCD invoke did not apply its configured delta.'

# Continuous checks stop at the configured count and automatic removal ends the source status.
$repeat = [Zjcs.Combat.Official.FightBattleStatusState]::new()
$repeat.ClassId = 999001; $repeat.InstanceId = 4; $repeat.OwnerId = 1; $repeat.CreatorId = 1
$repeat.DurationRound = -1; $repeat.CurDurationRound = -1; $repeat.HasHpLessThan = $true
$repeat.HpLessThan = 2; $repeat.HpLessThanMaxCount = 2; $repeat.HpLessThanTryAfterInvoke = $true
$repeat.HpLessThanAutoDestroy = $true
$owner.Statuses.Clear(); $owner.Statuses.Add($repeat)
[void][Zjcs.Combat.Official.FightStatusTriggerRuntime]::Apply($owner, $catalog, $false,
    $null, [Zjcs.Combat.Official.FightRandomStream]::new(17), $null, $units)
Assert-Hp ($repeat.HpLessThanTriggeredCount -eq 2 -and $owner.Statuses.Count -eq 0) `
    'HP-less-than automatic removal or count handling failed.'

# AutoDestory means remove at the configured maximum, not at the first invocation.
# Keep the real threshold skill and vary only count/continuous-check options.
foreach ($maximum in 0, 3, -1) {
    $counted = $catalog.CreateStatus(24202, 1, 1, 9)
    $counted.HpLessThanMaxCount = $maximum
    $counted.HpLessThanTryAfterInvoke = $false
    $owner.Hp = 1
    $owner.Statuses.Clear(); $owner.Statuses.Add($counted)
    $invocations.Clear()
    for ($attempt = 1; $attempt -le 4; $attempt++) {
        [void][Zjcs.Combat.Official.FightStatusTriggerRuntime]::Apply($owner, $catalog, $false,
            $null, [Zjcs.Combat.Official.FightRandomStream]::new(17), $null, $units, $invocations)
        $expectedCount = $(if ($maximum -lt 0) { $attempt } else { [Math]::Min($attempt, $maximum) })
        Assert-Hp ($counted.HpLessThanTriggeredCount -eq $expectedCount) `
            "HP threshold max=$maximum consumed the wrong trigger count at attempt $attempt."
        $expectedAlive = $maximum -le 0 -or $attempt -lt $maximum
        Assert-Hp ($owner.Statuses.Contains($counted) -eq $expectedAlive) `
            "HP threshold max=$maximum removed its status before the limit at attempt $attempt."
        Assert-Hp ($invocations.Count -eq $expectedCount) `
            "HP threshold max=$maximum lost or repeated its configured skill."
    }
}

Write-Output 'Battle HP-threshold checks passed: official death status, configured skill, HP limit, count and auto-removal.'

# TryAtStart is an additional check, not a filter that disables later HP-change checks.
$startAndLater = $catalog.CreateStatus(24202, 1, 1, 8)
$owner.Hp = 100
$owner.Statuses.Clear(); $owner.Statuses.Add($startAndLater)
$invocations.Clear()
[void][Zjcs.Combat.Official.FightStatusTriggerRuntime]::Apply($owner, $catalog, $true,
    $null, [Zjcs.Combat.Official.FightRandomStream]::new(17), $null, $units, $invocations)
Assert-Hp ($invocations.Count -eq 0 -and $startAndLater.HpLessThanTriggeredCount -eq 0) 'Full HP consumed the start threshold'
$owner.Hp = 30
[void][Zjcs.Combat.Official.FightStatusTriggerRuntime]::Apply($owner, $catalog, $false,
    $null, [Zjcs.Combat.Official.FightRandomStream]::new(17), $null, $units, $invocations)
Assert-Hp ($invocations.Count -eq 1 -and $invocations[0].Trigger.EntityId -eq 10170) 'TryAtStart incorrectly disabled ordinary HP changes'
