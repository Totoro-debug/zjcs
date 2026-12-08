using System;
using System.Globalization;

namespace Zjcs.Offline.Progression
{
    // The existing durable recipe-use marker is the local item-used record.
    // Queries retain source filtering and SourceOperate.None's any-record branch.
    public static class OfflineCookingUseHistory
    {
        private const string Prefix = "cooking:used-item:";
        public static string Marker(int item, int source) => Prefix + source + ":" + item;

        public static bool HasUsed(OfflinePlayerProgress player, int item, int source)
        {
            var records = player?.AppliedInventoryEventIds;
            if (records == null) return false;
            if (source != 0) return records.Contains(Marker(item, source));
            string suffix = ":" + item.ToString(CultureInfo.InvariantCulture);
            foreach (var record in records) {
                if (record == null || !record.StartsWith(Prefix, StringComparison.Ordinal)
                    || !record.EndsWith(suffix, StringComparison.Ordinal)) continue;
                int length = record.Length - Prefix.Length - suffix.Length;
                if (length <= 0) continue;
                string operation = record.Substring(Prefix.Length, length);
                if (int.TryParse(operation, NumberStyles.Integer, CultureInfo.InvariantCulture, out _)) return true;
            }
            return false;
        }
    }
}
