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
    public sealed class OfflineEquipmentPlayerState : IEquipmentIconPlayer, IEquipPropDataProvider, IEquipmentRedDotServices
    {
        private readonly OfflineCharacterProgressionService progression;
        private readonly OfflineEquipmentDetailData data;
        private readonly OfficialEquipmentCatalog catalog;
        private readonly OfflineEquipmentPropSource props;
        private readonly OfflineGemPropSource gems;
        private readonly Func<int> planesRank;
        private readonly Func<int, int> seasonForRank;
        private readonly Func<int, int, int, bool> gemLimited;
        private OfflinePlayerProgress Current => progression.Player;

        public OfflineEquipmentPlayerState(OfflineCharacterProgressionService progression, OfflineEquipmentDetailData data,
            ulong playerId, Func<int> planesRank, Func<int, int> seasonForRank, Func<int, int, int, bool> gemLimited)
        {
            this.progression = progression ?? throw new ArgumentNullException(nameof(progression));
            this.data = data ?? throw new ArgumentNullException(nameof(data));
            catalog = progression.EquipmentCatalog;
            props = new OfflineEquipmentPropSource(catalog, progression.Catalog.RankOfSubRank);
            gems = new OfflineGemPropSource(catalog);
            Id = playerId;
            this.planesRank = planesRank ?? throw new ArgumentNullException(nameof(planesRank));
            this.seasonForRank = seasonForRank ?? throw new ArgumentNullException(nameof(seasonForRank));
            this.gemLimited = gemLimited ?? throw new ArgumentNullException(nameof(gemLimited));
        }
        public ulong Id { get; }
        public int Rank => progression.Catalog.RankOfSubRank(Current.SubRank);
        public int Level => Current.Level;
        public int SubRank => Current.SubRank;
        public int Profession => Current.Wardrobe.Profession;
        public IEquipmentIconPlayer Player => this;
        public event Action<int, int> OnEquipUpgrade;
        public event Action<int, int, int> OnInlayGem, OnTakeOffGem;
        public event Action<int, ulong, ulong> OnEquipUpdate;
        public event Action<ulong, bool> OnEquipLockedUpdate;
        public event Action<int> OnLevelUpdate;
        public event Action<int, int> OnProfessionChange;
        public event Action<IEquipmentIconItem, long, object> OnItemCountUpdate;

        public bool IsEquipWorn(ulong index) => Current.Equipment.Equipped.Any(slot => checked((ulong)slot.InstanceId) == index);
        public bool IsPutOnEquip(ulong index) => IsEquipWorn(index);
        public bool IsEquipLocked(ulong index) => data.Instance(index)?.Locked ?? false;
        public bool TryGetEquip(int position, out IEquipmentIconItem item)
        {
            var slot = Current.Equipment.Equipped.FirstOrDefault(value => value.Position == position);
            item = slot == null || slot.InstanceId == 0 || data.Instance(checked((ulong)slot.InstanceId)) == null
                ? null : data.Item(checked((ulong)slot.InstanceId));
            return item != null;
        }
        public Dictionary<int, int> GetGemsByEquipItem(IProfessionItemData value)
        {
            if (!(value is IEquipmentIconItem item)) return new Dictionary<int, int>();
            int position = catalog.PositionForItem(item.Id);
            if (!TryGetEquip(position, out var worn) || worn.ItemIndex != item.ItemIndex) return new Dictionary<int, int>();
            return data.Instance(item.ItemIndex).Gems.ToDictionary(gem => gem.Slot, gem => gem.ItemId);
        }
        public List<int> GetGems(int position)
            => TryGetEquip(position, out var item)
                ? data.Instance(item.ItemIndex).Gems.Where(gem => catalog.Find("item", gem.ItemId) != null)
                    .Select(gem => gem.ItemId).ToList() : new List<int>();
        public int GetEquipUpgradeLevel(int position, int rank, out int blessLevel)
        {
            blessLevel = 0;
            var slot = Current.Equipment.SlotProgress.FirstOrDefault(value => value.Position == position);
            if (slot == null) return 0;
            int season = seasonForRank(rank);
            blessLevel = slot.BlessLevels.FirstOrDefault(value => value.SeasonId == season)?.Level ?? 0;
            return slot.BaseLevel + blessLevel;
        }
        public int GetUpgradeLevel(int position) => GetEquipUpgradeLevel(position, planesRank(), out _);
        public bool IsLimitInlayGem(int index, int position, int rank) => gemLimited(index, position, rank);
        public bool CanUpgradeEquip(int position) => TryGetEquip(position, out _) && progression.QuoteEquipmentUpgrade(position)?.CanUpgrade == true;

        public void GetSuitEquipClassIds(int suitId, ref List<int> result)
        {
            if (suitId == 0) return;
            foreach (var slot in Current.Equipment.Equipped)
            {
                var instance = data.Instance(checked((ulong)slot.InstanceId));
                if (instance == null || instance.SuitId != suitId || data.Info(instance.ItemId).Rank != Rank) continue;
                if (result == null) result = new List<int>();
                result.Add(instance.ItemId);
            }
        }
        public List<int> GetEffectPropIds(int position, IEquipmentIconItem selected)
        {
            var values = props.EffectivePropertyIds(Current, selected == null ? null : data.Instance(selected.ItemIndex),
                ScoreContext(Current.Level));
            return values.TryGetValue(position, out var result) ? result : new List<int>();
        }
        public bool IsEquipmentType(int type) => catalog.Rows("equip_type").Any(row => Int(row, "ItemType") == type);
        public int CanEquip(int profession, int itemType, int position)
        {
            var row = catalog.Rows("equip_type").FirstOrDefault(value => Int(value, "ItemType") == itemType);
            if (row == null) return 1139;
            if (!((List<object>)row["Professions"]).Any(value => Convert.ToInt32(value) == profession)) return 1134;
            return Int(row, "EquipPos") == position ? 0 : 1114;
        }
        public IEnumerable<IEquipmentIconItem> FindItemsByPositionTypes(int position)
            => Current.Equipment.Instances.Where(item => catalog.PositionForItem(item.ItemId) == position)
                .Select(item => data.Item(checked((ulong)item.InstanceId)));
        public bool IsBetterEquipItem(IProfessionItemData value, out long scoreDiff)
        {
            var item = (IEquipmentIconItem)value;
            int position = catalog.PositionForItem(item.Id);
            if (CanEquip(Profession, ((IEquipmentIconInfo)item.Info).ItemType, position) != 0)
            { scoreDiff = 0; return false; }
            scoreDiff = EquipScore(item);
            if (!TryGetEquip(position, out var worn)) return true;
            if (worn.ItemIndex == item.ItemIndex) { scoreDiff = 0; return false; }
            if (CanEquip(Profession, ((IEquipmentIconInfo)worn.Info).ItemType, position) != 0) return true;
            scoreDiff -= EquipScore(worn);
            return scoreDiff > 0;
        }

        // EquipItemComparer uses the current level for list ordering and a
        // separate no-blessing baseline for the displayed score/better marker.
        public long CachedEquipScore(IEquipmentIconItem item)
            => Score(item, Current.Level, data.Instance(item.ItemIndex).BlessLevel);
        public long EquipScore(IEquipmentIconItem item) => EquipScore(item, out _);
        public long EquipScore(IEquipmentIconItem item, out long blessing)
        {
            var instance = data.Instance(item.ItemIndex) ?? throw new InvalidOperationException("Missing equipment instance.");
            int noBlessLevel = Math.Min(Current.Level,
                OfflineCharacterExperience.BaseLevelLimit(Current.SubRank, progression.Catalog.LevelLimits));
            long baseline = Score(item, noBlessLevel, 0);
            if (data.Info(item.Id).Rank == Rank && instance.BlessLevel > 0)
            {
                long total = Score(item, Current.Level, instance.BlessLevel);
                blessing = total - baseline;
                return total;
            }
            blessing = 0;
            return baseline;
        }
        private long Score(IEquipmentIconItem item, int level, int bless)
        {
            var instance = data.Instance(item.ItemIndex) ?? throw new InvalidOperationException("Missing equipment instance.");
            int position = catalog.PositionForItem(item.Id);
            var parameter = new OfflineEquipmentInstance { InstanceId = instance.InstanceId, ItemId = instance.ItemId,
                ItemLevel = instance.ItemLevel, BlessLevel = bless, SecondaryProperty = instance.SecondaryProperty,
                SuitId = instance.SuitId, Terms = instance.Terms };
            var view = new OfflinePlayerProgress { Level = level, SubRank = Current.SubRank, Wardrobe = Current.Wardrobe,
                Equipment = new OfflineEquipmentProfile { SlotProgress = new List<OfflineEquipmentSlotProgress> {
                    new OfflineEquipmentSlotProgress { Position = position, BaseLevel = GetUpgradeLevel(position) } } } };
            return props.CalculateItemCombatRating(view, parameter, ScoreContext(level), gems.PropertiesForItems(GetGems(position)));
        }
        private CharacterPropScoreContext ScoreContext(int level)
        {
            int rank = planesRank();
            return new CharacterPropScoreContext { Level = level, SubRank = Current.SubRank, Props = progression.PropertyCalculator.Props,
                BasicRef = CharacterPropBasicRef.Build(level, Current.SubRank, progression.PropertyCalculator.Props,
                    progression.PropertyCalculator.LevelProps), Inputs = new CharacterPropCalculationInputs(rank,
                        seasonForRank(rank), props.ResonanceProps(Current)) };
        }

        // The owner calls these after the durable transaction/reload, keeping
        // the original notification payload and subscriber ordering.
        public void NotifyEquip(int position, ulong from, ulong to) => OnEquipUpdate?.Invoke(position, from, to);
        public void NotifyLock(ulong index, bool value) => OnEquipLockedUpdate?.Invoke(index, value);
        public void NotifyUpgrade(int position, int level) => OnEquipUpgrade?.Invoke(position, level);
        public void NotifyGem(bool inlaid, int position, int index, int itemId)
        { if (inlaid) OnInlayGem?.Invoke(position, index, itemId); else OnTakeOffGem?.Invoke(position, index, itemId); }
        public void NotifyLevel(int level) => OnLevelUpdate?.Invoke(level);
        public void NotifyProfession(int from, int to) => OnProfessionChange?.Invoke(from, to);
        public void NotifyItem(IEquipmentIconItem item, long previous, object source) => OnItemCountUpdate?.Invoke(item, previous, source);
        private static int Int(Dictionary<string, object> row, string key)
            => Convert.ToInt32(row[key], CultureInfo.InvariantCulture);
    }
}
