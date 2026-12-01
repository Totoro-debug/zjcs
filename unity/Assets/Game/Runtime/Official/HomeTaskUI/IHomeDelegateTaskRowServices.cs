using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.Partners;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.HomeTaskUI
{
    public interface IHomeDelegateNpcInfo
    {
        bool IsStarGodNpc { get; }
        string FigureImage { get; }
    }

    // Original task/NPC/material/resource operations consumed by the delegate row.
    // The host owns the existing profile and native dialogs; no layout is made here.
    public interface IHomeDelegateTaskRowServices : IHomeTaskRowServices
    {
        IHomeDelegateNpcInfo NpcInfo(int npcId);
        bool HasMetNpc(int npcId);
        NpcRosterItem Npc(int npcId);
        (long current, long target)? NpcMeetProgress(int npcId);
        long NpcFriendshipReward(PlayerTask task, int npcId);
        IProfessionAssetOperation<Sprite> LoadSprite(string path);
        string MapBackgroundPath(int mapId);
        string MonsterIconPath(int monsterId);
        int MainMonster(PlayerTask task);
        int FirstMapForMonster(int monsterId);
        bool TryItemSourceMap(int itemId, out int mapId);
        TaskListLiteItemForDelegateTask.GoalType GoalType(PlayerTask task);
        IEnumerable<KeyValuePair<int,long>> MissingHandInItems(PlayerTask task);
        long CanMergeAmount(int itemId, bool recursive);
        void GetMergeMaterialIds(int itemId, HashSet<int> result, bool recursive);
        void SetRequireCountInfo(ItemIcon icon, long count);
        // Original DelegateTaskSubmitConfirmDialog: auto-merge text with item/count;
        // goto / oneKeyHandIn buttons, custom width and cancel auto-execute disabled.
        void OpenAutoMergeConfirmation(int itemId, long count, Action confirm, Action goTo);
        void QuickMerge(int itemId, long count, Action<bool> completed);
        void OpenDelegateTaskDetail(PlayerTask task);
    }
}
