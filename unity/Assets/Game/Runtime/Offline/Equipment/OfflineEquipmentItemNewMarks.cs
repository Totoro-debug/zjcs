using System;
using System.Collections.Generic;
using System.Linq;

namespace Zjcs.Offline.Equipment
{
    // ItemNewMarkManager is a player-session service, not a saved property of
    // an item class. Non-overlapping equipment uses the actual instance index.
    public sealed class OfflineEquipmentItemNewMarks
    {
        private static string currentPlayer;
        private static OfflineEquipmentItemNewMarks current;
        private readonly HashSet<long> indices = new HashSet<long>();
        public static OfflineEquipmentItemNewMarks SelectPlayer(string identity)
        {
            if (string.IsNullOrEmpty(identity)) throw new ArgumentException("A local player identity is required.");
            if (!string.Equals(currentPlayer, identity, StringComparison.OrdinalIgnoreCase))
            { currentPlayer = identity; current = new OfflineEquipmentItemNewMarks(); }
            return current;
        }
        public static void EndPlayerSession()
        { current?.indices.Clear(); current = null; currentPlayer = null; }
        public void OnItemCountUpdate(long index, long previous, long count)
        {
            if (previous == 0 && count > 0) indices.Add(index);
            else if (previous > 0 && count == 0) indices.Remove(index);
        }
        public long[] Snapshot() => indices.ToArray();
        public void Remove(long index) => indices.Remove(index);
    }
}
