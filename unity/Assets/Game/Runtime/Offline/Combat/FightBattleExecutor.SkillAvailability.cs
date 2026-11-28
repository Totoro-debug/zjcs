namespace Zjcs.Combat.Official
{
    public sealed partial class FightBattleExecutor
    {
        private bool? ConfiguredCureAvailability(FightBattleUnitState actor,
            FightBattleSkillDefinition skill)
            => FightSkillLogicRuntime.CureAvailability(actor, skill, units, statusCatalog);

        private bool? ConfiguredPositionAvailability(FightBattleUnitState actor,
            FightBattleSkillDefinition skill)
        {
            if (skill.SkillTargetType != 2) return null;
            var hits = FightBattleHitCollector.CollectAll(skill, includeRootViews: true);
            FightBattleHitDefinition parent = null;
            foreach (var hit in hits)
                if (hit.IsCustomTarget && hit.EntityId == 12063) { parent = hit; break; }
            if (parent == null) return null;
            var children = new System.Collections.Generic.List<FightBattleHitDefinition>();
            foreach (var hit in hits)
                if (ReferenceEquals(hit.PreviousCustomHit, parent)) children.Add(hit);
            return FightHitChainExecution.TrySelectNearestFriendlyCell(parent, children,
                new FightHitTargetSelectionContext {
                    Source = actor, TargetingSource = actor, Units = units, Skill = skill,
                    Cast = FightBattleSkillCastPresentation.Capture(actor, skill, null),
                    CanPlaceSummon = (child, cell, ignored) => CanPlaceCustomSummon(actor, child, cell, ignored)
                }, out _, out _, out _);
        }
    }
}
