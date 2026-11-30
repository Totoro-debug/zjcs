using System;
using System.Collections.Generic;

namespace Zjcs.Offline.Progression
{
    public readonly struct OfflineEquipmentPropertyValue
    {
        public readonly int Type;
        public readonly long Value, BlessValue, RawBlessValue;
        public OfflineEquipmentPropertyValue(int type, long value, long bless, long rawBless)
        { Type = type; Value = value; BlessValue = bless; RawBlessValue = rawBless; }
    }

    public sealed partial class OfflineEquipmentPropSource
    {
        // Shared by the native detail and the formal property chunk. Keep the
        // original two truncations and distinguish raw from effective blessing.
        public OfflineEquipmentPropertyValue MainPropertyValue(int itemId, int level, int upgradeLevel,
            int blessLevel, int planesRank, bool main, int secondaryType = 0)
        {
            var equip = catalog.Find("equip", itemId)
                ?? throw new ArgumentException("Unknown official equipment.", nameof(itemId));
            int type = main ? Integer(equip, "MainPropType") : secondaryType;
            return MainPropertyValue(equip, level, upgradeLevel, blessLevel, planesRank,
                Integer(catalog.Find("item", itemId), "LimitRank"), main, type);
        }

        private OfflineEquipmentPropertyValue MainPropertyValue(Dictionary<string, object> equip,
            int level, int upgradeLevel, int blessLevel, int planesRank, int equipRank, bool main, int type)
        {
            string prefix = main ? "Main" : "Sec";
            long basis = catalog.PropertyValue(Integer(equip, prefix + "PropId"), level, type);
            double upgrade = catalog.PropertyValue(Integer(equip, prefix + "UpgradePropId"), upgradeLevel, type) / 10000.0;
            double rank = catalog.PropertyValue(Integer(equip, prefix + "RankPropId"), level, type) / 10000.0;
            long value = (long)(basis * (1.0 + upgrade) * (1.0 + rank));
            double scale = blessLevel <= 0 ? 0.0
                : catalog.PropertyValue(Integer(equip, "Bless" + prefix + "PropId"), blessLevel, type) / 10000.0;
            long raw = (long)(value * scale);
            long bless = equipRank == planesRank ? raw : 0;
            return new OfflineEquipmentPropertyValue(type, value + bless, bless, raw);
        }

        public OfflineEquipmentPropertyValue NormalPropertyValue(int itemId, int type, double factor,
            int level, int blessLevel, int planesRank)
        {
            var equip = catalog.Find("equip", itemId)
                ?? throw new ArgumentException("Unknown official equipment.", nameof(itemId));
            return NormalPropertyValue(equip, type, factor, level, blessLevel, planesRank,
                Integer(catalog.Find("item", itemId), "LimitRank"));
        }

        private OfflineEquipmentPropertyValue NormalPropertyValue(Dictionary<string, object> equip,
            int type, double factor, int level, int blessLevel, int planesRank, int equipRank)
        {
            long value = (long)(catalog.PropertyValue(Integer(equip, "OtherPropId"), level, type) * factor);
            double scale = blessLevel <= 0 ? 0.0
                : catalog.PropertyValue(Integer(equip, "BlessOtherPropId"), blessLevel, type) / 10000.0;
            long raw = (long)(value * scale);
            long bless = equipRank == planesRank ? raw : 0;
            return new OfflineEquipmentPropertyValue(type, value + bless, bless, raw);
        }
    }
}
