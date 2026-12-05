using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeAwardUI;

namespace Zjcs.Official.HomeCartWindowsUI
{
    // Shared award presentation consumes committed receipts and an icon owner.
    public interface IHomeAwardPanelServices
    {
        bool HasPlayer { get; }
        IHomeAwardItemServices AwardItemServices { get; }
        ItemInfo GetAwardItemInfo(int itemId);
        bool IsIgnoreShowAward(int itemId);
        bool CanUseItem(int itemId);
        void MergeAwardData(List<AwardData> awards);
        void EnableAwardItemDetailUseButton(GameObject window);
        void Close(GameObject window);
    }
}
