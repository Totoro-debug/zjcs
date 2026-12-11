using System;
using System.Collections.Generic;
using UnityEngine.Events;
using Zjcs.Official.CookingUI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.HomeFurnaceIndicators
{
    public interface IFurnaceGemTipScope
    {
        UnityEvent OnCanMergeStateChanged { get; }
        bool CanMergeState { get; }
    }
    public interface IFurnaceTipNodeServices : IFurnaceIndicatorServices
    {
        IFurnaceGemTipScope GemScope { get; }
    }
    public interface IFurnaceEquipmentSplitServices
    {
        event Action<IProfessionItemData,long,object> OnItemCountUpdate;
        event Action<int,ulong,ulong> OnEquipUpdate;
        event Action<IDictionary<int,long>> OnSplitItem;
        event Action<ulong,bool> OnEquipLockedUpdate;
        int Profession { get; }
        IReadOnlyList<int> EquipTypes { get; }
        int EquipSplitRedDotThreshold { get; }
        int EquipPositionForType(int itemType);
        bool IsFunctionLimited(int functionType);
        IReadOnlyCollection<IProfessionItemData> FindEquipmentByType(int itemType);
        bool TryGetEquipped(int equipPosition,out IProfessionItemData item);
        bool IsEquipLocked(ulong itemIndex);
        ulong ItemIndex(IProfessionItemData item);
        int ItemType(IProfessionItemInfo info);
        long EquipScore(IProfessionItemData item,out long blessScore);
        int CanEquip(int profession,int itemType,int equipPosition);
        IReadOnlyList<int> BlueDotSplitTypes { get; }
        int TreasurePieceItemType { get; }
        bool HasTreasurePieceCanSplit { get; }
        IReadOnlyCollection<IProfessionItemData> FindBlueDotSplitItems();
        bool CanSplitBlueDotItem(IProfessionItemData item);
    }
    public interface IFurnaceEquipmentTipServices : IFurnaceTipNodeServices
    {
        IFurnaceEquipmentSplitServices EquipmentSplit { get; }
    }
    public interface IFurnaceIndicatorServices
    {
        ICookingViewPlayer Player { get; }
        ICookingViewCatalog Catalog { get; }
        ICookingNewMarkManager NewMarks { get; }
        long CookingRecoveryCountThreshold { get; }
        int ItemType(IProfessionItemInfo info);
        bool HasFurnace { get; }
        void GetUnlockedCookingByEffectType(int type, ICookingViewPlayer player, ref List<ICookingViewRecipe> recipes);
        IDisposable SubscribeNewMarks(Action changed);
        bool GemManagerAvailable { get; }
        UnityEvent OnCanMergeStateChanged { get; }
        bool CanMergeState { get; }
        bool GemMergeLimited { get; }
        bool InlayLimited { get; }
        void ShowWeaponInlay(bool withoutTabGroup, bool hideRedDot);
    }
}
