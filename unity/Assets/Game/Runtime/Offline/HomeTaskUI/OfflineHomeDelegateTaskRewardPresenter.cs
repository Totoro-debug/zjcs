using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using TaskUI = Zjcs.Official.HomeTaskUI;

namespace Zjcs.Offline.HomeTaskUI
{
    // TaskDataUtils.InitRewardIconWithProbability over the selected delegate
    // closure. Those definitions have no RewardRuleIdWithProbability; ordinary
    // icons therefore read fixed plus persisted random rewards only.
    public sealed class OfflineHomeDelegateTaskRewardPresenter
    {
        readonly OfflineHomeDelegateTaskPlayer player;
        readonly OfflineHomeTaskItemAssets items;
        public OfflineHomeDelegateTaskRewardPresenter(OfflineHomeDelegateTaskPlayer player, OfflineHomeTaskItemAssets items)
        {
            this.player = player ?? throw new ArgumentNullException(nameof(player));
            this.items = items ? items : throw new ArgumentNullException(nameof(items));
        }
        public void Populate(TaskUI.PlayerTask task, TaskUI.IItemIconManager manager, Transform slot,
            List<TaskUI.ItemIcon> results, int ignoredAwardId = -1)
        {
            if (manager == null || !slot || results == null) throw new ArgumentException("Bind the native task reward owner and slot.");
            var counts = player.RewardCounts(task, false);
            foreach (var icon in slot.GetComponentsInChildren<TaskUI.ItemIcon>(false)) manager.RecycleIcon(icon);
            foreach (var reward in items.SortRewards(counts, ignoredAwardId)) {
                var icon = manager.GetIcon(reward.Key, slot) as OfflineHomeTaskRewardIcon
                    ?? throw new InvalidOperationException("The native task item icon pool is required.");
                icon.Native.SetClickPopupInfoDialog().SetCountTextScale(ItemIcon.sTextScale);
                icon.Native.SetAttachment(ItemIconAttachmentType.ProbabilityTip, reward.Value <= 0);
                icon.Native.SetCount(reward.Value);
                results.Add(icon);
            }
        }
    }
}
