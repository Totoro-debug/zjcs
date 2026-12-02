using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeTaskUI;
using Zjcs.Official.PartnersUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.HomeTaskCostUI;
using NativeIcon = Zjcs.Official.ProfessionUI.ItemIcon;

namespace Zjcs.Official.HomeDelegateTaskDetailUI
{
    // Actual task/profile queries and original shared NPC/icon/window services.
    // The controller neither generates task rewards nor owns transactions.
    public interface IHomeDelegateTaskDetailServices
    {
        IHomeTaskServices Tasks { get; }
        IHomeTaskCostServices Cost { get; }
        IPartnerGiftUiServices Friendship { get; }
        string Description(PlayerTask task);
        int PublishNpcId(PlayerTask task);
        PartnerGiftNpcInfo NpcInfo(int npcId);
        NpcRoleType NpcRole(int npcId);
        // Hold the loaded prefab in the original resource bag before creating
        // the model, then apply the original initial-animation override.
        IProfessionAssetOperation<GameObject> LoadNpcFigure(int npcId);
        GameObject InstantiateNpcFigure(GameObject prefab, Transform parent);
        void InitializeNpcFigureAnimation(GameObject model, int npcId);
        bool TryFriendshipReward(PlayerTask task, int npcId, out int amount);
        bool IsFinished(PlayerTask task);
        bool CanHandIn(PlayerTask task);
        bool IsHandInCondition(ICondition condition);
        void HandIn(PlayerTask task, Action success);
        void Submit(PlayerTask task, long count, Action success);
        IReadOnlyList<(int Key, long Value)> SortedRewards(PlayerTask task);
        NativeIcon GetRewardIcon(int itemId, Transform parent);
        void RecycleRewardIcon(NativeIcon icon);
        void Close(GameObject window);
    }
}
