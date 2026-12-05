using UnityEngine;
using Zjcs.Official.HomeAwardUI;
using Zjcs.Official.ItemAppearanceUI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.AppearanceDetailUI
{
    public interface IAppearanceItemDetailServices
    {
        ItemInfo GetItemInfo(int itemId);
        AppendAppearanceInfo GetAppearanceInfo(int itemId);
        bool IsTimeLimit(ItemInfo info);
        bool HasConfigFashionExp(int itemId, ItemType type, Quality quality);
        long GetConfigFashionExp(int itemId, ItemType type, Quality quality);
        Sex Sex { get; }
        bool GetAppearanceCanUseBySex(int itemId, Sex sex);
        void SetUIGray(GameObject target, bool gray);
        void PopupPreviewAppearance(int itemId);
        void SystemMessage(string key);
    }
}
