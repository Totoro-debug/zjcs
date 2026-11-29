using System;
using System.Collections.Generic;
using Zjcs.Official.BattleResultUI;
using Zjcs.Official.HomeAwardUI;

namespace Zjcs.Official.DungeonSettlementUI
{
    public interface IDailyDungeonAwardContentHost
    {
        bool HasLocalPlayer { get; }
        void MergeAwardData(List<AwardData> awards);
        bool IsIgnoreShowAward(int itemId);
        void InitAwardItem(AwardPanelItem item, AwardData award,
            Action<HomeAwardIcon,AwardData> initializeIcon, bool isSelf);
    }
}
