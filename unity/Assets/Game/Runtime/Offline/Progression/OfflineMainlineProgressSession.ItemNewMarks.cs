using System.Collections.Generic;
using System.Linq;
using Zjcs.Offline.Skills;
using Zjcs.Offline.Equipment;

namespace Zjcs.Offline.Progression
{
    public sealed partial class OfflineMainlineProgressSession
    {
        public static void EndPlayerSession()
        {
            OfflinePlayerSessionNotifications.EndPlayerSession();
            OfflineSkillItemNewMarks.EndPlayerSession();
            OfflineEquipmentItemNewMarks.EndPlayerSession();
        }
        private OfflineSkillItemNewMarks itemNewMarks;
        public bool IsNewSessionItem(int itemId) => itemNewMarks.IsNewItem(itemId);
        public void RemoveNewSessionItem(int itemId) => itemNewMarks.RemoveNewItem(itemId);
        private OfflineEquipmentItemNewMarks EquipmentItemMarks => OfflineEquipmentItemNewMarks.SelectPlayer(System.IO.Path.GetFullPath(savePath));
        public long[] NewEquipmentItemIndices() => EquipmentItemMarks.Snapshot();
        public void RemoveNewEquipmentItem(long index) => EquipmentItemMarks.Remove(index);

        private void UpdateSessionItemMarks(OfflinePlayerProgress previous, OfflinePlayerProgress next)
        {
            var beforeEquipment = previous.Equipment.Instances.Select(item => item.InstanceId).ToHashSet();
            var afterEquipment = next.Equipment.Instances.Select(item => item.InstanceId).ToHashSet();
            foreach (long index in beforeEquipment.Union(afterEquipment))
                EquipmentItemMarks.OnItemCountUpdate(index, beforeEquipment.Contains(index) ? 1 : 0,
                    afterEquipment.Contains(index) ? 1 : 0);
            Dictionary<int, long> Counts(OfflinePlayerProgress player) {
                var counts = player.Inventory.GroupBy(value => value.ItemId)
                    .ToDictionary(group => group.Key, group => group.Sum(value => value.Count));
                foreach (var skill in player.Skills.Skills)
                    if (skill.Rank > 0) counts[skill.ClassId] = 1;
                return counts;
            }
            var before = Counts(previous);
            var after = Counts(next);
            foreach (int item in before.Keys.Union(after.Keys)) {
                before.TryGetValue(item, out long preCount);
                after.TryGetValue(item, out long count);
                itemNewMarks.OnItemCountUpdate(item, preCount, count);
            }
        }
    }
}
