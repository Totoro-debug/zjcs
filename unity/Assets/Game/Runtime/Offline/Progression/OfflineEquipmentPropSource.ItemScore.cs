using System;
using System.Collections.Generic;
using System.Linq;
using Zjcs.Offline.Equipment;

namespace Zjcs.Offline.Progression
{
    public sealed partial class OfflineEquipmentPropSource
    {
        // BattleFormulaHandler.GetEquipScoreRating / CalcEquipRating. A list
        // candidate is scored in isolation, so it includes every original
        // non-normal term rather than the worn loadout's mutex-filtered terms.
        // The caller supplies the current slot's gem properties, including for
        // an unworn candidate, as EquipItemComparer.GetCachedEquipScore does.
        public long CalculateItemCombatRating(OfflinePlayerProgress player, OfflineEquipmentInstance instance,
            CharacterPropScoreContext context, IReadOnlyDictionary<int, long> inlaidGemProps = null)
        {
            if (player == null || instance == null || context == null) throw new ArgumentNullException();
            long result = context.Common(BaseItemProps(player, instance, context));
            if (inlaidGemProps != null) result += context.Common(inlaidGemProps);
            result += SuitCombatRating(player, instance, context);
            foreach (var term in instance.Terms ?? new List<OfflineEquipmentTerm>())
                if (term != null && term.PropertyId > 0)
                    result += TermCombatRating(player, new TermCandidate { Instance = instance, Term = term }, context);
            return result;
        }

        // PlayerEquipDataExt.GetEquipEffectSpecialProp includes an unworn
        // selected item alongside the current outfit before the common mutex
        // solver runs. The temporary view never changes the durable loadout.
        public Dictionary<int, List<int>> EffectivePropertyIds(OfflinePlayerProgress player,
            OfflineEquipmentInstance selected, CharacterPropScoreContext context)
        {
            if (player == null || context == null) throw new ArgumentNullException();
            var view = player;
            if (selected != null && !player.Equipment.Equipped.Any(slot => slot.InstanceId == selected.InstanceId))
            {
                var equipment = new OfflineEquipmentProfile {
                    Instances = new List<OfflineEquipmentInstance>(player.Equipment.Instances),
                    Equipped = new List<OfflineEquippedSlot>(player.Equipment.Equipped),
                    SlotProgress = player.Equipment.SlotProgress };
                if (!equipment.Instances.Any(item => item.InstanceId == selected.InstanceId)) equipment.Instances.Add(selected);
                equipment.Equipped.Add(new OfflineEquippedSlot {
                    Position = catalog.PositionForItem(selected.ItemId), InstanceId = selected.InstanceId });
                view = new OfflinePlayerProgress { Level = player.Level, SubRank = player.SubRank,
                    Equipment = equipment, Wardrobe = player.Wardrobe };
            }
            var result = new Dictionary<int, List<int>>();
            foreach (var candidate in EffectiveTerms(view, context))
            {
                if (candidate.Instance == null) continue;
                int position = catalog.PositionForItem(candidate.Instance.ItemId);
                if (!result.TryGetValue(position, out var terms)) result.Add(position, terms = new List<int>());
                terms.Add(candidate.Term.PropertyId);
            }
            return result;
        }
    }
}
