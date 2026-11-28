using System;
using System.Collections.Generic;

namespace Zjcs.Combat.Official
{
    internal sealed partial class FightHitChainExecution
    {
        private readonly Dictionary<FightBattleHitDefinition, List<FightBattleHitDefinition>> customChildren
            = new Dictionary<FightBattleHitDefinition, List<FightBattleHitDefinition>>();

        internal static bool UsesCustomSummonPlacement(FightBattleSkillDefinition skill)
        {
            if (skill == null || skill.SkillTargetType != 2) return false;
            foreach (var hit in FightBattleHitCollector.CollectAll(skill, includeRootViews: true))
                if (hit.IsCustomTarget && SupportsSummonPlacement(hit.EntityId)) return true;
            return false;
        }

        private static bool SupportsSummonPlacement(int entityId)
            => entityId == 12063 || entityId == 13303 || entityId == 13673;

        private FightHitTargetSelection SelectCustom(Step step, FightHitTargetSelectionContext context,
            FightBattleHitTiming.Flight flight)
        {
            // Missing server resolvers use the confirmed per-skill placement
            // policy, while sharing the original scope and occupancy checks.
            if (!SupportsSummonPlacement(step.Hit.EntityId))
                throw new NotSupportedException("Unconfirmed custom target placement: " + step.Hit.EntityId);
            var center = new FightGridPoint(context.Source.X, context.Source.Y);
            var offsets = FightBattleTargeting.TransformScope(step.Hit.Scope,
                step.Hit.ScopeTransform, context.Source, step.Cast);
            customChildren.TryGetValue(step.Original, out var children);
            if (step.Hit.EntityId == 12063)
            {
                if (TrySelectNearestFriendlyCell(step.Hit, children, context,
                    out var friend, out var cell, out int index))
                {
                    float delay = step.Hit.ScopeEntries != null && index < step.Hit.ScopeEntries.Count
                        ? step.Hit.ScopeEntries[index].Delay : 0f;
                    float trigger = FightBattleHitTiming.EffectDelay(step.Hit, step.Cast, center, flight) + delay;
                    foreach (var child in children)
                        pending.Add(new Step { Original = child, Hit = child.AtDelay(trigger + child.CustomLinkDelay),
                            Cast = step.Cast.WithHitOrigin(center), CustomTarget = friend, CustomCell = cell,
                            Order = ++serial });
                }
                return new FightHitTargetSelection(new List<FightBattleUnitState>(),
                    new List<FightHitOccurrence>(), new List<FightGridPoint>(), new List<FightGridPoint> { center });
            }
            FightBattleUnitState target = null;
            foreach (var candidate in context.Targets)
                if (FightBattleTargeting.IsEligibleSkillTarget(context.TargetingSource ?? context.Source,
                    candidate, context.Skill)) { target = candidate; break; }
            if (target != null && children != null && offsets != null)
            {
                if (context.CanPlaceSummon == null)
                    throw new InvalidOperationException("Custom summon placement requires the battle occupancy check.");
                int best = -1, bestTarget = int.MaxValue, bestSource = int.MaxValue;
                for (int index = 0; index < offsets.Count; index++)
                {
                    var cell = center + offsets[index];
                    if (!CanPlaceChildren(children, context, cell, 0)) continue;
                    int targetDistance = BodyDistance(cell, target);
                    int sourceDistance = BodyDistance(cell, context.Source);
                    if (targetDistance > bestTarget || targetDistance == bestTarget && sourceDistance >= bestSource) continue;
                    best = index; bestTarget = targetDistance; bestSource = sourceDistance;
                }
                bool fallback = best < 0;
                var selected = fallback ? center : center + offsets[best];
                // Only the caster is ignored on the confirmed last-resort cell;
                // other occupants and all map/body checks still apply.
                if (!fallback || CanPlaceChildren(children, context, selected, context.Source.Id))
                {
                    float scopeDelay = !fallback && step.Hit.ScopeEntries != null && best < step.Hit.ScopeEntries.Count
                        ? step.Hit.ScopeEntries[best].Delay : 0f;
                    float trigger = FightBattleHitTiming.EffectDelay(step.Hit, step.Cast, center, flight) + scopeDelay;
                    foreach (var child in children)
                        pending.Add(new Step { Original = child, Hit = child.AtDelay(trigger + child.CustomLinkDelay),
                            Cast = step.Cast.WithHitOrigin(center), CustomTarget = target, CustomCell = selected,
                            SummonOnSourceFallback = fallback, Order = ++serial });
                }
            }
            return new FightHitTargetSelection(new List<FightBattleUnitState>(),
                new List<FightHitOccurrence>(), new List<FightGridPoint>(), new List<FightGridPoint> { center });
        }

        internal static bool TrySelectNearestFriendlyCell(FightBattleHitDefinition parent,
            IReadOnlyList<FightBattleHitDefinition> children, FightHitTargetSelectionContext context,
            out FightBattleUnitState friend, out FightGridPoint selected, out int selectedIndex)
        {
            friend = null; selected = default; selectedIndex = -1;
            if (children == null || children.Count == 0) return false;
            if (context.CanPlaceSummon == null)
                throw new InvalidOperationException("Custom summon placement requires the battle occupancy check.");
            var center = new FightGridPoint(context.Source.X, context.Source.Y);
            var offsets = FightBattleTargeting.TransformScope(parent.Scope,
                parent.ScopeTransform, context.Source, context.Cast);
            if (offsets == null) return false;
            int bestDistance = int.MaxValue;
            for (int index = 0; index < offsets.Count; index++)
            {
                var cell = center + offsets[index];
                if (!CanPlaceChildren(children, context, cell, 0)) continue;
                foreach (var candidate in context.Units)
                {
                    if (!FightBattleTargeting.IsEligibleSkillTarget(context.TargetingSource ?? context.Source,
                        candidate, context.Skill)) continue;
                    int distance = BodyDistance(cell, candidate);
                    // Keep the first configured cell on a tie. The caster is a
                    // normal friendly reference, with no extra distance tiebreak.
                    if (distance >= bestDistance) continue;
                    bestDistance = distance; friend = candidate; selected = cell; selectedIndex = index;
                }
            }
            return selectedIndex >= 0;
        }

        private static bool CanPlaceChildren(IReadOnlyList<FightBattleHitDefinition> children,
            FightHitTargetSelectionContext context, FightGridPoint cell, int ignoredUnitId)
        {
            foreach (var child in children)
                if (!context.CanPlaceSummon(child, cell, ignoredUnitId)) return false;
            return true;
        }

        private static int BodyDistance(FightGridPoint cell, FightBattleUnitState unit)
        {
            int distance = Math.Abs(cell.X - unit.X) + Math.Abs(cell.Y - unit.Y);
            if (unit.BodyOffsets != null)
                foreach (var offset in unit.BodyOffsets)
                    distance = Math.Min(distance, Math.Abs(cell.X - unit.X - offset.X) + Math.Abs(cell.Y - unit.Y - offset.Y));
            return distance;
        }
    }
}
