using System;
using Zjcs.Offline.Equipment;
using Zjcs.Official.EquipmentUI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.EquipmentUI
{
    // Preserve the shared ItemInfo and expose the equipment PartInfo consumed
    // by the original native ItemIconEquip. Images and quality stay shared.
    public sealed class OfflineEquipmentUiInfo : IEquipmentIconInfo
    {
        private readonly IProfessionItemInfo item;
        public OfflineEquipmentUiInfo(IProfessionItemInfo item, int itemType, int rank, int position)
        {
            this.item = item ?? throw new ArgumentNullException(nameof(item));
            ItemType = itemType;
            PartInfo = new EquipmentIconInfo { Rank = rank, TypeInfo = new EquipmentIconTypeInfo { EquipPos = position } };
        }
        public int ItemType { get; }
        public object PartInfo { get; }
        public int ClassId => item.ClassId;
        public string Icon => item.Icon;
        public string IconEffect => item.IconEffect;
        public Quality Quality => item.Quality;
        public bool CanOverlap => item.CanOverlap;
        public object GetFakeIcon() => item.GetFakeIcon();
    }

    public sealed class OfflineEquipmentUiItem : IEquipmentIconItem
    {
        private readonly Func<OfflineEquipmentInstance> current;
        private readonly int itemId;
        public OfflineEquipmentUiItem(Func<OfflineEquipmentInstance> current, IEquipmentIconInfo info, ulong playerId)
        {
            this.current = current ?? throw new ArgumentNullException(nameof(current));
            Info = info ?? throw new ArgumentNullException(nameof(info));
            var instance = current();
            if (instance == null || instance.InstanceId <= 0 || instance.ItemId != info.ClassId)
                throw new ArgumentException("The native equipment item must identify an actual profile instance.");
            ItemIndex = checked((ulong)instance.InstanceId);
            itemId = instance.ItemId;
            PlayerId = playerId;
        }
        public ulong PlayerId { get; }
        public ulong ItemIndex { get; }
        public int Id => itemId;
        public IProfessionItemInfo Info { get; }
        // Each non-overlapping equipment instance is one PlayerItemData record.
        public long Count => current() == null ? 0 : 1;
        public Quality GetQuality() => Info.Quality;
        // The durable equipment model has no ItemParamExpireTime; retain the
        // original GetItemParamExpireTime()?.CanExpire() ?? false branch.
        public bool CanExpire() => false;
        public void ValidateEquipmentParameters()
        {
            var instance = current();
            if (instance == null || instance.InstanceId != checked((long)ItemIndex) || instance.ItemId != itemId)
                throw new InvalidOperationException("The native equipment item no longer belongs to this profile.");
        }
    }
}
