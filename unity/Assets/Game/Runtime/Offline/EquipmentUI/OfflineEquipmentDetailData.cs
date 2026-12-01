using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using Zjcs.Offline.Equipment;
using Zjcs.Offline.Progression;
using Zjcs.Official.EquipmentUI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.EquipmentUI
{
    // Read-only native UI projections. Mutating a projected parameter (the
    // original detail clamps its displayed level) must never edit the save.
    public sealed class OfflineEquipmentDetailData
    {
        private readonly OfflineCharacterProgressionService progression;
        private readonly OfficialEquipmentCatalog catalog;
        private readonly OfflineEquipmentPropSource properties;
        private readonly Func<int, IProfessionItemInfo> itemInfo;
        private readonly ulong playerId;
        private readonly Dictionary<int, EquipmentDetailInfo> infos = new Dictionary<int, EquipmentDetailInfo>();

        public OfflineEquipmentDetailData(OfflineCharacterProgressionService progression,
            Func<int, IProfessionItemInfo> itemInfo, ulong playerId)
        {
            this.progression = progression ?? throw new ArgumentNullException(nameof(progression));
            catalog = progression.EquipmentCatalog ?? throw new ArgumentException("Official equipment rules are required.");
            properties = new OfflineEquipmentPropSource(catalog, progression.Catalog.RankOfSubRank);
            this.itemInfo = itemInfo ?? throw new ArgumentNullException(nameof(itemInfo));
            this.playerId = playerId;
        }

        public OfflineEquipmentInstance Instance(ulong index)
            => progression.Player.Equipment.Instances.FirstOrDefault(value => checked((ulong)value.InstanceId) == index);

        public IEquipmentIconItem Item(ulong index)
        {
            var instance = Instance(index) ?? throw new InvalidOperationException("The equipment instance is absent from this profile.");
            return new OfflineEquipmentUiItem(() => Instance(index), Info(instance.ItemId).ItemInfo, playerId);
        }

        public EquipmentDetailInfo Info(int itemId)
        {
            if (infos.TryGetValue(itemId, out var cached)) return cached;
            var equip = catalog.Find("equip", itemId) ?? throw new ArgumentException("Unknown official equipment.", nameof(itemId));
            var item = catalog.Find("item", itemId) ?? throw new InvalidOperationException("Equipment item metadata is absent.");
            int position = catalog.PositionForItem(itemId), rank = Int(item, "LimitRank");
            var info = new EquipmentDetailInfo {
                ClassId = itemId, Rank = rank, Level = Int(equip, "Level"), BlessLevel = Int(equip, "BlessLevel"),
                LevelExtension = Int(equip, "LevelExtension"), AppendAppearanceItemId = Int(equip, "AppendAppearanceItemId"),
                Position = position, ItemInfo = new OfflineEquipmentUiInfo(itemInfo(itemId), Int(item, "ItemType"), rank, position),
                SuitId = Map(equip, "SuitId")?.ToDictionary(pair => int.Parse(pair.Key, CultureInfo.InvariantCulture),
                    pair => Convert.ToInt32(pair.Value, CultureInfo.InvariantCulture)) };
            infos.Add(itemId, info);
            return info;
        }

        public EquipmentParam Parameters(IEquipmentIconItem item)
        {
            if (item == null || item.PlayerId != playerId) throw new ArgumentException("A local equipment instance is required.");
            item.ValidateEquipmentParameters();
            var instance = Instance(item.ItemIndex);
            if (instance == null || instance.ItemId != item.Id) throw new InvalidOperationException("Equipment identity changed.");
            return new EquipmentParam {
                Level = instance.ItemLevel, BlessLevel = instance.BlessLevel,
                SecPropType = (ProfessionPropertyType)instance.SecondaryProperty, EquipSuitId = instance.SuitId,
                // OfficialEquipmentGenerator preserves the original post-generation
                // order; subsequent replace operations retain the dictionary slot.
                HasSorted = true,
                OtherProps = (instance.Terms ?? new List<OfflineEquipmentTerm>()).Select((term, index) =>
                    new KeyValuePair<int, EquipmentPropBase>(index, Project(term))).ToDictionary(pair => pair.Key, pair => pair.Value),
                InlayGems = (instance.Gems ?? new List<OfflineEquipmentGem>()).ToDictionary(gem => gem.Slot, gem => gem.ItemId) };
        }

        public EquipmentParam Preview(EquipmentDetailInfo info)
            => new EquipmentParam { Level = info.Level, BlessLevel = info.BlessLevel, EquipSuitId = 0 };

        public static int FinalLevel(EquipmentDetailInfo info, int playerLevel, int parameterLevel)
            => Math.Max(parameterLevel, Math.Min(parameterLevel + info.LevelExtension, playerLevel));

        public EquipmentPropertyValue Main(PlayerEquipPropContext context, int upgradeLevel)
            => Project(properties.MainPropertyValue(context.EquipInfo.ClassId, context.EquipParam.Level,
                upgradeLevel, context.EquipParam.BlessLevel, context.ServerRank, true));

        public EquipmentPropertyValue Secondary(PlayerEquipPropContext context, int upgradeLevel)
            => Project(properties.MainPropertyValue(context.EquipInfo.ClassId, context.EquipParam.Level,
                upgradeLevel, context.EquipParam.BlessLevel, context.ServerRank, false, (int)context.EquipParam.SecPropType));

        public EquipmentPropertyValue Normal(PlayerEquipValueContext value)
        {
            var term = value.EquipPropBase as EquipmentNormalPropValue
                ?? throw new ArgumentException("The original normal-property row requires a normal equipment term.");
            var context = value.PlayerEquipPropContext;
            return Project(properties.NormalPropertyValue(context.EquipInfo.ClassId, (int)term.PropType, term.PropFactor,
                context.EquipParam.Level, context.EquipParam.BlessLevel, context.ServerRank));
        }

        public (int minimum, int maximumExclusive) OtherPropertyCountRange(EquipmentDetailInfo info)
        {
            var equip = catalog.Find("equip", info.ClassId);
            var types = List(equip, "OtherPropTypes");
            if (Bool(equip, "OtherPropFix"))
            {
                if (types == null) throw new InvalidOperationException("Fixed official terms require OtherPropTypes.");
                return (types.Count, types.Count + 1);
            }
            if (types != null && types.Count > 0) return (types.Count, types.Count + 1);
            int quality = Int(catalog.Find("item", info.ClassId), "Quality"), index = Int(equip, "EquipRankIndex");
            var rank = catalog.Rows("equip_rank").Single(row => Int(row, "Quality") == quality && Int(row, "Index") == index);
            var limits = List(rank, "RankOtherPropNums");
            switch (limits.Count)
            {
                case 2: return (Convert.ToInt32(limits[0]), Convert.ToInt32(limits[1]) + 1);
                case 1: return (Convert.ToInt32(limits[0]), Convert.ToInt32(limits[0]) + 1);
                default: return (0, 1); // Original EquipRankInfo error fallback.
            }
        }

        private static EquipmentPropertyValue Project(OfflineEquipmentPropertyValue value)
            => new EquipmentPropertyValue { Type = (ProfessionPropertyType)value.Type, Value = value.Value,
                BlessValue = value.BlessValue, RawBlessValue = value.RawBlessValue };

        private static EquipmentPropBase Project(OfflineEquipmentTerm term)
        {
            if (term == null) return null;
            var copy = new OfflineEquipmentTerm { Type = term.Type, PropertyId = term.PropertyId,
                PropertyType = term.PropertyType, Factor = term.Factor, Group = term.Group, SkillQuality = term.SkillQuality,
                Indices = term.Indices == null ? null : new List<int>(term.Indices) };
            EquipmentPropBase result = term.Type == 1
                ? new EquipmentNormalPropValue { PropType = (ProfessionPropertyType)term.PropertyType, PropFactor = term.Factor }
                : new EquipmentPropBase();
            result.PropId = term.PropertyId;
            result.AttributeType = (EquipAttributeType)term.Type;
            result.ImplementationType = term.Type == 4 || term.Type == 5 ? AttributeImplType.PassiveSkill : AttributeImplType.Prop;
            result.Source = copy;
            return result;
        }

        private static int Int(Dictionary<string, object> row, string key)
            => row.TryGetValue(key, out var value) ? Convert.ToInt32(value, CultureInfo.InvariantCulture) : 0;
        private static bool Bool(Dictionary<string, object> row, string key)
            => row.TryGetValue(key, out var value) && Convert.ToBoolean(value, CultureInfo.InvariantCulture);
        private static List<object> List(Dictionary<string, object> row, string key)
            => row.TryGetValue(key, out var value) ? value as List<object> : null;
        private static Dictionary<string, object> Map(Dictionary<string, object> row, string key)
            => row.TryGetValue(key, out var value) ? value as Dictionary<string, object> : null;
    }
}
