using System;
using System.Collections.Generic;
using System.Linq;
using Zjcs.Offline.Equipment;
using Zjcs.Offline.Progression;
using R = EquipmentSelectionReference;

public static class EquipmentPropertyValuesChecks
{
    private static int Int(Dictionary<string, object> row, string key)
        => row.TryGetValue(key, out var value) ? Convert.ToInt32(value) : 0;
    private static void Require(bool value, string message)
    { if (!value) throw new InvalidOperationException(message); }

    public static string Run(string json)
    {
        var catalog = OfficialEquipmentCatalog.Load(json);
        var source = new OfflineEquipmentPropSource(catalog, value => value);
        R.Parsers.Instance.LevelPropParser.Resolve = (id, level, type) => catalog.PropertyValue(id, level, (int)type);
        int count = 0, blessed = 0;
        // Exercise real rows through the verbatim official methods, including
        // mismatched planes and separate raw/effective blessing values.
        foreach (var row in catalog.Rows("equip").Where((value, index) => index % 31 == 0))
        {
            int itemId = Int(row, "ClassId"), rank = Int(catalog.Find("item", itemId), "LimitRank");
            var info = new R.EquipInfo {
                Rank = (R.Rank)rank, MainPropType = (R.PropType)Int(row, "MainPropType"),
                MainPropId = Int(row, "MainPropId"), MainUpgradePropId = Int(row, "MainUpgradePropId"),
                MainRankPropId = Int(row, "MainRankPropId"), BlessMainPropId = Int(row, "BlessMainPropId"),
                SecPropId = Int(row, "SecPropId"), SecUpgradePropId = Int(row, "SecUpgradePropId"),
                SecRankPropId = Int(row, "SecRankPropId"), BlessSecPropId = Int(row, "BlessSecPropId"),
                OtherPropId = Int(row, "OtherPropId"), BlessOtherPropId = Int(row, "BlessOtherPropId") };
            foreach (int level in new[] { 3, 37 })
            foreach (int upgrade in new[] { 0, 16 })
            foreach (int bless in new[] { 0, 2 })
            foreach (int planes in new[] { rank, rank + 1 })
            {
                var main = R.BattleFormula.Instance.CalcEquipMainProps(info, level, upgrade, bless,
                    (R.Rank)planes, out long mainBless, out long rawMainBless);
                Check(source.MainPropertyValue(itemId, level, upgrade, bless, planes, true),
                    (int)main.type, main.propVal, mainBless, rawMainBless);
                var sec = R.BattleFormula.Instance.CalcEquipSecProps(info, (R.PropType)4, level, upgrade, bless,
                    (R.Rank)planes, out long secBless, out long rawSecBless);
                Check(source.MainPropertyValue(itemId, level, upgrade, bless, planes, false, 4),
                    4, sec.PropVal, secBless, rawSecBless);
                double factor = (double).73125f;
                long normal = R.BattleFormula.Instance.CalcEquipOtherPropValue(info, (R.PropType)4, factor,
                    level, bless, (R.Rank)planes, out long normalBless, out long rawNormalBless);
                Check(source.NormalPropertyValue(itemId, 4, factor, level, bless, planes),
                    4, normal, normalBless, rawNormalBless);
                if (normalBless != 0) blessed++;
                var player = new OfflinePlayerProgress { Level = level, SubRank = planes };
                var instance = new OfflineEquipmentInstance { InstanceId = 1, ItemId = itemId,
                    ItemLevel = level, BlessLevel = bless, SecondaryProperty = 4,
                    Terms = new List<OfflineEquipmentTerm> { new OfflineEquipmentTerm {
                        Type = 1, PropertyId = -1, PropertyType = 4, Factor = (float)factor } } };
                player.Equipment.Instances.Add(instance);
                player.Equipment.Equipped.Add(new OfflineEquippedSlot { Position = catalog.PositionForItem(itemId), InstanceId = 1 });
                player.Equipment.SlotProgress.Add(new OfflineEquipmentSlotProgress {
                    Position = catalog.PositionForItem(itemId), BaseLevel = upgrade });
                var expected = new Dictionary<int, long>();
                expected[(int)main.type] = main.propVal;
                expected.TryGetValue(4, out long old); expected[4] = old + sec.PropVal + normal;
                var actual = source.CalculateProps(player);
                foreach (var pair in expected)
                    Require((actual.TryGetValue(pair.Key, out long value) ? value : 0) == pair.Value,
                        "Formal equipment chunk differs from the original main/secondary/normal formulas.");
                count += 4;
            }
        }
        Require(blessed > 0, "The official sampled rows must exercise normal-property blessing.");
        return "Official equipment property comparisons passed: " + count + "; blessed normal cases=" + blessed;
    }

    private static void Check(OfflineEquipmentPropertyValue value, int type, long expected, long bless, long raw)
        => Require(value.Type == type && value.Value == expected && value.BlessValue == bless && value.RawBlessValue == raw,
            "Equipment UI value differs from the original formula, including raw/effective blessing.");
}
