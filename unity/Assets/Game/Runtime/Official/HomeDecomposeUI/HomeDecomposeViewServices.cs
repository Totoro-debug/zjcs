using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using ItemType = Zjcs.Official.TreasurePanelData.ItemType;

namespace Zjcs.Official.HomeDecomposeUI
{
    // Explicit leaves of the original client controllers. A scene must supply
    // its real inventory, original split strategies, comparer and transactions.
    public interface IHomeDecomposeItemInfo : IProfessionItemInfo
    {
        ItemType ItemType { get; }
        Dictionary<int, long> RecycleReward { get; }
        int GetRecycleGroupCount();
    }
    public abstract class HomeDecomposeItemData : IProfessionItemData
    {
        public abstract int Id { get; }
        public abstract ulong ItemIndex { get; }
        public abstract long Count { get; }
        public abstract IHomeDecomposeItemInfo Info { get; }
        IProfessionItemInfo IProfessionItemData.Info => Info;
        public abstract Quality GetQuality();
        public abstract bool CanExpire();
        public abstract HomeDecomposeItemData CloneWrapForAnother();
        public abstract void SetCount(long count);
    }
    public interface IHomeDecomposeItemComparer
    {
        int DecomposeComparer(HomeDecomposeItemData left, HomeDecomposeItemData right);
        void ClearEquiptScoreCache();
    }
    public interface IHomeDecomposePlayer
    {
        HomeDecomposeItemData GetItem(ulong index);
        IReadOnlyCollection<HomeDecomposeItemData> FindItemsByType(IEnumerable<ItemType> types);
        bool IsFunctionLimit(int quality);
        bool IsEquipLocked(ulong index);
        bool IsEquipWorn(ulong index);
        bool IsBetterEquipItem(HomeDecomposeItemData item, IHomeDecomposeItemComparer comparer, out int position);
        bool IsEquipItemCanEquiped(HomeDecomposeItemData item);
        event Action<ulong, bool> OnEquipLockedUpdate;
        event Action<int, ulong, ulong> OnEquipUpdate;
        event Action<HomeDecomposeItemData, int> OnItemStatusChanged;
    }
    public interface IHomeDecomposeViewServices
    {
        IHomeDecomposePlayer Player { get; }
        IReadOnlyCollection<ItemType> EquipTypes { get; }
        IReadOnlyCollection<ItemType> SplitItemTypes { get; }
        IReadOnlyList<object> SplitFunctionConditions { get; }
        IDisposable SubscribeCondition(object condition, Action callback);
        IHomeDecomposeItemComparer CreateComparer(IHomeDecomposePlayer player);
        long GetFinallyCanSplitCount(HomeDecomposeItemData item);
        bool CheckCanShow(HomeDecomposeItemData item, long count, out int errorCode);
        bool CheckTreasurePieceCountValid(IHomeDecomposePlayer player, Dictionary<ulong, long> items,
            out int groupCount, out int itemId);
        IEnumerable<KeyValuePair<int, long>> GetPieceGroupSplitAward(IEnumerable<HomeDecomposeItemData> items);
        IHomeDecomposeItemInfo GetItemInfo(int id);
        string GetItemName(int id);
        void Broadcast(string key, params object[] args);
        void Confirm(string key, Action confirmed);
        void Decompose(Dictionary<ulong, long> items, Action succeeded);
        void ReportInvalidIndex(ulong index);
        int GetEquipPosition(ItemType type);
        void PopupEquipmentCompare(int position, ulong index);
        GameObject InstantiateUi(GameObject prefab, Transform parent, bool worldPositionStays);
    }
}
