using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Events;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.HomeGemMergeUI
{
    public interface IHomeGemMergeItemInfo : IProfessionItemInfo
    {
        int Rank { get; }
        int LimitRank { get; }
        HomeGemMergePartInfo PartInfo { get; }
    }
    public sealed class HomeGemMergePartInfo
    {
        public int GemType, Rank;
        public IHomeGemMergeItemInfo ItemInfo;
    }
    public sealed class HomeGemMergeItemData
    {
        public int Index, ClassId;
        public bool IsEquiped;
        public EquipPos EquipPos;
        public IHomeGemMergeItemInfo Info;
    }
    public sealed class HomeGemMergeRule
    {
        public int AllRequireCount, NeedMaterialRank;
        public long CostMoney;
        public bool IsHighRankMerge;
    }
    public sealed class HomeGemMergeStack
    {
        public IHomeGemMergeItemInfo Info;
        public long Count;
    }
    public interface IHomeGemMergeEquipmentPlayer
    {
        IReadOnlyCollection<HomeGemMergeStack> FindGemItems();
        IEnumerable<KeyValuePair<EquipPos, object>> EquipManager { get; }
        IEnumerable<KeyValuePair<int, int>> GetInaidGemData(object equipment);
    }
    public interface IHomeGemMergeCatalog
    {
        int MaxRank { get; }
        int LowRankGemRankLimit { get; }
        HomeGemMergeRule Get(int rank);
    }
    // The owner supplies actual ordered gems, current tables and shared icons.
    // These client controls do not create inventory or perform merge transactions.
    public interface IHomeGemMergeViewServices
    {
        UnityEvent OnRefreshGemList { get; }
        List<HomeGemMergeItemData> GetSortedGemListByRank(int rank);
        HomeGemMergeItemData GetGemDataByIndex(int index);
        HomeGemMergeRule GetMergeRule(int rank);
        int GetItemId(int gemType, int playerRank, int rank);
        int LowRankGemRankLimit { get; }
        int GemLevelLimit { get; }
        bool IsMaxGemRank(IHomeGemMergeItemInfo info);
        bool IsGemMergeMaterial(int rank, out int minimum, out int maximum);
        bool CanGemMerge(HomeGemMergeItemData gem);
        ItemIcon GetIcon(IHomeGemMergeItemInfo info, Transform slot);
        void RecycleIcon(ItemIcon icon);
        string Text(string key, params object[] args);
        void Broadcast(string text);
        void Confirm(string text, Action confirmed);
        void ReportError(string text);
    }
}
