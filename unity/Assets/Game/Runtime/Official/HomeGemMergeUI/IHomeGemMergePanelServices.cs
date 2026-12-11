using System;
using System.Collections.Generic;
using Zjcs.Official.HomeAwardUI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.HomeGemMergeUI
{
    public sealed class HomeGemMergeRequest
    {
        public List<int> GemClassIds;
        public HomeGemMergeItemData MainGemData;
    }
    public sealed class HomeGemMergeAward
    {
        public bool IsGemMerge;
        public List<AwardData> DataList;
    }
    public sealed class HomeGemMergeNavigateResult
    {
        public bool IsSuccess;
        public string TipMsg;
    }
    public interface IHomeGemMergePanelServices : IHomeGemMergeViewServices
    {
        int HighRankGemMinRank { get; }
        int MoneyId { get; }
        bool MergeAllLimited { get; }
        bool CanJumpEquipmentInlay { get; }
        int GemCount { get; }
        IHomeGemMergeEquipmentPlayer Player { get; }
        IHomeGemMergeCatalog Catalog { get; }
        IHomeGemMergeItemInfo GetItemInfo(int id);
        HomeGemMergePartInfo GetGemPartInfo(int id);
        void RegisterAwardHandler(Func<HomeGemMergeAward, bool> handler);
        void RemoveAwardHandler(Func<HomeGemMergeAward, bool> handler);
        bool AwardManagerAvailable { get; }
        void SortAwards(List<AwardData> awards);
        void Merge(HomeGemMergeRequest request, Action succeeded);
        void MergeAll(Action succeeded);
        void ShowAwards(List<AwardData> awards, bool mergeItems, Action<ItemIconGem> bindIcon);
        void ShowError(int error);
        int FurnaceMapClassId { get; }
        int FurnaceEntityClassId { get; }
        IEnumerable<int> GetFurnaceEntityIds(int mapClassId, int entityClassId);
        void Navigate(int mapClassId, int entityId, Action<HomeGemMergeNavigateResult> completed);
        bool IsValidNavigationTip(string text);
        void BroadcastNavigationTip(string text);
    }
}
