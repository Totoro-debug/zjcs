using System;
using Zjcs.Official.DungeonSettlementUI;
using Zjcs.Offline.World;

namespace Zjcs.Offline.DungeonSettlementUI
{
    public interface IDailyDungeonClaimWindows
    {
        void SystemMessage(string key);
        void BuyCount();
        void Confirm(Action<IDailyDungeonClaimConfirmDialog> configure);
        void ClaimCompleted(DailyDungeonSettlementResult result);
    }
}
