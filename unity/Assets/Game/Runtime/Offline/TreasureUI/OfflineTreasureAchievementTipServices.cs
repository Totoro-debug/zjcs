using System;
using System.Collections.Generic;
using System.Linq;
using Zjcs.Offline.Progression;
using Zjcs.Official.HomePetGachaUI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.TreasureUI
{
    // The authored main-window indicator shares the same saved gift owner as
    // its achievement page. The original indicator retains visibility rules.
    public sealed class OfflineTreasureAchievementTipServices : IHomeAchievementRedDotServices, IDisposable
    {
        sealed class Subscription : IDisposable
        {
            Action release;
            public Subscription(Action release) => this.release = release;
            public void Dispose() { var action = release; release = null; action?.Invoke(); }
        }
        readonly OfflineTreasureAchievementPanelSource source;
        readonly OfflineTreasureGiftService gifts;
        readonly List<int> groupedIds;
        readonly HashSet<int> showAllTypes;
        readonly HashSet<Action> conditions = new HashSet<Action>();
        bool limited, disposed;
        public OfflineTreasureAchievementTipServices(OfflineTreasureAchievementPanelSource source,
            OfflineTreasureGiftService gifts, IEnumerable<int> groupedIds, IEnumerable<int> showAllTypes)
        {
            this.source = source ?? throw new ArgumentNullException(nameof(source));
            this.gifts = gifts ?? throw new ArgumentNullException(nameof(gifts));
            this.groupedIds = new List<int>(groupedIds ?? throw new ArgumentNullException(nameof(groupedIds)));
            this.showAllTypes = new HashSet<int>(showAllTypes ?? throw new ArgumentNullException(nameof(showAllTypes)));
            limited = source.AchievementGroupLimited;
            source.Changed += Changed;
            gifts.RewardGroupReceived += RewardRecorded;
            gifts.RewardsReceivedBatch += RewardsRecorded;
        }
        public bool HasPlayer => !disposed;
        public object CreateKey(int type, string json) => source.CreateKey(type, json);
        static AchievementPanelKey Key(object key) => key as AchievementPanelKey
            ?? throw new ArgumentException("Use the original treasure gift key.", nameof(key));
        public bool ShowAllForType(object key) => showAllTypes.Contains(Key(key).AchievementType);
        public IEnumerable<object> GetKeysOfSameType(object key) => new[] { CreateKey(Key(key).AchievementType, null) };
        public bool KeysEqual(object left, object right) => Key(left).AchievementType == Key(right).AchievementType;
        public int GroupId(object key) => Key(key).GroupId != 0 ? Key(key).GroupId : gifts.Catalog.Groups(Key(key).AchievementType).Single();
        public List<int> GetAllAchievementGroupIds() => new List<int>(groupedIds);
        public bool IsAchievementGroupLimited() => source.AchievementGroupLimited;
        public bool HasAvailableReward(object key) => source.GetGroups(Key(key), false).Any(row => row.CanRewardsMaxIndex > row.GotRewardMaxIndex);
        public bool HasAvailableReward(List<object> keys) => keys.Any(HasAvailableReward);
        public IDisposable SubscribeAchievementGroupLimit(Action changed)
        {
            if (changed != null) conditions.Add(changed);
            return new Subscription(() => conditions.Remove(changed));
        }
        public event Action<int> OnRewardRecorded;
        public event Action<object> OnAchievementUpdated;
        public event Action OnRewardsRecorded;
        void Changed()
        {
            OnAchievementUpdated?.Invoke(CreateKey(15, null));
            OnAchievementUpdated?.Invoke(CreateKey(71, null));
        }
        void RewardRecorded(int group) => OnRewardRecorded?.Invoke(group);
        void RewardsRecorded() => OnRewardsRecorded?.Invoke();
        public void Synchronize()
        {
            if (disposed) return;
            source.Synchronize();
            bool next = source.AchievementGroupLimited;
            if (limited == next) return;
            limited = next;
            foreach (var changed in conditions.ToArray()) changed();
        }
        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            source.Changed -= Changed;
            gifts.RewardGroupReceived -= RewardRecorded;
            gifts.RewardsReceivedBatch -= RewardsRecorded;
            conditions.Clear();
            OnRewardRecorded = null; OnAchievementUpdated = null; OnRewardsRecorded = null;
        }
    }
}
