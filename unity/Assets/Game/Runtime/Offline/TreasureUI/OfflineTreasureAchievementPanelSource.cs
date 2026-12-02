using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.Progression;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TreasurePanelUI;
using Zjcs.Official.World.NativeLabelUI.Framework;

namespace Zjcs.Offline.TreasureUI
{
    // Both original gift tabs use the shared regular achievement panel. The
    // profile service owns every grant; this adapter only supplies live UI data.
    public sealed class OfflineTreasureAchievementPanelSource : IAchievementTypePanelServices,
        IAchievementPanelRefreshSource, IAchievementPanelBlackboardSource
    {
        readonly OfflineTreasureGiftService service;
        readonly Func<bool> groupLimited;
        readonly HashSet<int> sameTypes;
        readonly Func<int, Transform, IProfessionRewardIcon> icon;
        readonly Action<IProfessionRewardIcon> recycle;
        readonly Action<string> message;
        readonly Action<TreasureGiftClaimResult> failed;
        readonly Dictionary<int, (long progress, int can, int got)> observed = new Dictionary<int, (long, int, int)>();
        public int AchievementPanelShowCount { get; }
        public bool AchievementGroupLimited => groupLimited();
        public IAchievementPanelSource Source => this;
        public event Action Changed;
        public event Action<AchievementPanelBlackboardKey> BlackboardChanged;

        public OfflineTreasureAchievementPanelSource(OfflineTreasureGiftService service, int panelShowCount,
            Func<bool> groupLimited, IEnumerable<int> sameTypes,
            Func<int, Transform, IProfessionRewardIcon> icon, Action<IProfessionRewardIcon> recycle,
            Action<string> message, Action<TreasureGiftClaimResult> failed)
        {
            this.service = service ?? throw new ArgumentNullException(nameof(service));
            if (panelShowCount <= 0) throw new ArgumentOutOfRangeException(nameof(panelShowCount));
            AchievementPanelShowCount = panelShowCount;
            this.groupLimited = groupLimited ?? throw new ArgumentNullException(nameof(groupLimited));
            this.sameTypes = new HashSet<int>(sameTypes ?? throw new ArgumentNullException(nameof(sameTypes)));
            this.icon = icon ?? throw new ArgumentNullException(nameof(icon));
            this.recycle = recycle ?? throw new ArgumentNullException(nameof(recycle));
            this.message = message ?? throw new ArgumentNullException(nameof(message));
            this.failed = failed ?? throw new ArgumentNullException(nameof(failed));
            Capture(false);
        }

        public AchievementPanelKey CreateKey(int achievementType, string jsonParam)
        {
            // Original InitDataKeyDict also creates the inactive None tab key.
            if (achievementType != 0 && achievementType != 15 && achievementType != 71 || !string.IsNullOrEmpty(jsonParam))
                throw new NotSupportedException("Unbound treasure gift achievement key.");
            return new AchievementPanelKey(achievementType, json: jsonParam);
        }
        public IReadOnlyList<AchievementPanelGroup> GetGroups(AchievementPanelKey key, bool receiveSameType)
        {
            if (key == null) throw new ArgumentNullException(nameof(key));
            CreateKey(key.AchievementType, key.JsonParam);
            var groups = service.Catalog.Groups(key.AchievementType);
            if (key.GroupId != 0 && !groups.Contains(key.GroupId))
                throw new ArgumentOutOfRangeException(nameof(key), "The group belongs to another achievement type.");
            return groups.Where(group => key.GroupId == 0 || receiveSameType || sameTypes.Contains(key.AchievementType)
                || group == key.GroupId).Select(Group).ToArray();
        }
        AchievementPanelGroup Group(int group)
        {
            var state = service.ReadGroup(group);
            return new AchievementPanelGroup(state.Count, state.GotRewardMaxIndex, state.CanRewardsMaxIndex,
                index => Read(group, index));
        }
        AchievementPanelEntry Read(int group, int index)
        {
            var entry = service.Catalog.Get(group, index);
            var state = service.ReadGroup(group);
            string name = state.Type == 15 ? "TreasureStarCount" : "TreasureTimeSandCostItem";
            return new AchievementPanelEntry {
                Group = group, Index = index, CanGetReward = index > state.GotRewardMaxIndex && index <= state.CanRewardsMaxIndex,
                AlreadyGotReward = index <= state.GotRewardMaxIndex,
                Title = ("ui_achievement_title_" + name, null), Content = ("ui_achievement_content_" + name, null),
                Progress = (entry.Target, state.Progress), ProgressKey = Blackboard(state.Type), Reward = entry.Rewards
            };
        }
        static AchievementPanelBlackboardKey Blackboard(int type) => new AchievementPanelBlackboardKey(type == 15 ? 12 : 64, "ALL");
        public object Compact(long value) => CultureNumberArg.Compact(value);
        public IProfessionRewardIcon GetIcon(int itemId, Transform slot) => icon(itemId, slot);
        public void RecycleIcon(IProfessionRewardIcon value) => recycle(value);
        public void ShowSystemMessage(string key) => message(key);
        public void Claim(int group, int count, bool receiveSameType, Action success)
        {
            var result = service.Claim(group, count, receiveSameType,
                "treasure-gift-" + Guid.NewGuid().ToString("N"), DateTimeOffset.UtcNow.ToUnixTimeSeconds());
            if (!result.Transaction.IsApplied) { failed(result); return; }
            Synchronize();
            success?.Invoke();
        }
        // Called after actual cultivation/strengthening notifications or profile
        // reload. Refreshing an open tab never creates achievement checkpoints.
        public void Synchronize() => Capture(true);
        void Capture(bool notify)
        {
            bool changed = false;
            var progressTypes = new HashSet<int>();
            foreach (int group in service.Catalog.Groups(15).Concat(service.Catalog.Groups(71))) {
                var state = service.ReadGroup(group);
                var value = (state.Progress, state.CanRewardsMaxIndex, state.GotRewardMaxIndex);
                if (!observed.TryGetValue(group, out var old) || old != value) {
                    observed[group] = value; changed = true;
                    if (old.progress != state.Progress) progressTypes.Add(state.Type);
                }
            }
            if (!notify || !changed) return;
            foreach (int type in progressTypes) BlackboardChanged?.Invoke(Blackboard(type));
            Changed?.Invoke();
        }
    }
}
