using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeTaskUI;
using Zjcs.Official.PartnersUI;
using NativeIcon = Zjcs.Official.ProfessionUI.ItemIcon;

namespace Zjcs.Official.HomeDelegateTaskDetailUI
{
    // Actual task/profile queries and original shared NPC/icon/window services.
    // The controller neither generates task rewards nor owns transactions.
    public interface IHomeDelegateTaskDetailServices
    {
        IHomeTaskServices Tasks { get; }
        IPartnerGiftUiServices Friendship { get; }
        string Description(PlayerTask task);
        int PublishNpcId(PlayerTask task);
        PartnerGiftNpcInfo NpcInfo(int npcId);
        NpcRoleType NpcRole(int npcId);
        // Original LoadPrefab + UIUtils.Instantiate(KeepScale), followed by
        // TryOverrideNpcFigureModelInitAnimationPlay. The handle lives until disable.
        IDisposable InstantiateNpcFigure(int npcId, Transform parent);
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
