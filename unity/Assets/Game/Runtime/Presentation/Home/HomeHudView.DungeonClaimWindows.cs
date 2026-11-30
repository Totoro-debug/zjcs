using System;
using System.Linq;
using Zjcs.Offline.DungeonSettlementUI;
using Zjcs.Offline.World;
using Zjcs.Official.DungeonSettlementUI;
using Zjcs.Official.WorldUI;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeHudView
    {
        private sealed class NativeDailyDungeonClaimWindows : IDailyDungeonClaimWindows
        {
            private readonly HomeHudView owner;
            public NativeDailyDungeonClaimWindows(HomeHudView owner) { this.owner = owner; }
            public void SystemMessage(string key) => owner.Notify(owner.DungeonUiBindings.LocalizedText(key));
            public void BuyCount() => owner.OpenDailyDungeonBuyCountDialog();
            public void Confirm(Action<IDailyDungeonClaimConfirmDialog> configure)
                => owner.nativeCurrencyWindows.PopupConfirm(dialog => configure(new ClaimConfirmation(dialog)));
            public void ClaimCompleted(DailyDungeonSettlementResult result)
            {
                if (!result.Committed)
                {
                    owner.Notify("副本奖励领取失败，请重试");
                    return;
                }
                owner.dailyDungeonResultPanelAdapter?.ShowClaimedRewards(result.Items
                    .Select(item => new DailyDungeonClaimRewardDisplayItem(item.ItemId, item.Count, item.IsGradeReward)).ToArray());
                owner.RefreshDailyDungeonEntryPage();
                owner.Notify(result.HasRewardDetails ? "副本奖励领取成功" : "历史奖励已入库，明细不可恢复");
            }
        }

        private sealed class ClaimConfirmation : IDailyDungeonClaimConfirmDialog
        {
            private readonly WorldConfirmDialog dialog;
            public ClaimConfirmation(WorldConfirmDialog dialog) { this.dialog = dialog; }
            public void Init(DailyDungeonClaimTextArgs args, Action confirmed)
                => dialog.Init(new WorldConfirmTextArgs(args.Key, args.Args), confirmed);
            public void SetHintTextKey(DailyDungeonClaimTextArgs args)
                => dialog.SetHintTextKey(new WorldConfirmTextArgs(args.Key, args.Args));
        }
    }
}
