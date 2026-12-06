using System;
using System.Collections.Generic;
using System.Linq;
using Zjcs.Offline.HomeRebateEntries;
using Zjcs.Official.HomeActivityEntryUI;
using Zjcs.Official.HomeFunctionMenuUI;
using RedDotType = Zjcs.Official.BagTipDots.RedDotType;

namespace Zjcs.Offline.HomeActivityEntryUI
{
    // Scene data outlives each native window. Graphs, HUD buttons and pools
    // borrow the same entry identities and original red-dot agents.
    public sealed class OfflineHomeRebateActivityData : IHomeActivityEntryTipServices, IDisposable
    {
        sealed class Data : IHomeActivityEntryData
        {
            readonly OfflineHomeRebateEntryState.Record record;
            readonly Action click;
            readonly Dictionary<RedDotType, IActivityEntryRedDotBaseAgent> agents = new Dictionary<RedDotType, IActivityEntryRedDotBaseAgent>();
            public Data(OfflineHomeRebateEntryState.Record record, Action click)
            {
                this.record = record; this.click = click;
                Info = new HomeActivityEntryInfo(record.Category, record.PrefabPath);
                if (record.HasRedDot) agents.Add(RedDotType.RedDot, new ActivityEntryPayRebateRedDotAgent());
                foreach (var agent in agents.Values) agent.Init();
            }
            public ActivityEntryType Type => record.Type;
            public int Id => record.Id;
            public HomeActivityEntryInfo Info { get; }
            public DateTime? EndDateTime => record.EndDateTime;
            public string CustomMainTitleKey => null;
            public string CustomTimeKey => null;
            public IReadOnlyDictionary<RedDotType, IActivityEntryRedDotBaseAgent> ActivityEntryRedDotAgents => agents;
            public void FireActivityEntryClick() => click();
            public void Release() { foreach (var agent in agents.Values) agent.Release(); }
        }

        readonly OfflineHomeRebateEntryState state;
        readonly Func<bool> hasPlayer;
        readonly Dictionary<OfflineHomeRebateEntryState.Record, Data> records = new Dictionary<OfflineHomeRebateEntryState.Record, Data>();
        IHomeActivityEntryData[] ordered = Array.Empty<IHomeActivityEntryData>();
        bool disposed;
        public bool HasPlayer => !disposed && hasPlayer();
        public IReadOnlyList<IHomeActivityEntryData> ActivityEntryDatas => Array.AsReadOnly(ordered);
        public IEnumerable<HomeMenuConfigurationRules.ActivityCategoryType> ActivityCategories
            => ordered.Select(value => (HomeMenuConfigurationRules.ActivityCategoryType)value.Info.ActivityCategoryType).Distinct();
        public event Action ActivitiesUpdated;
        public event Action<IHomeActivityEntryData> ActivityAdded;
        public event Action<IHomeActivityEntryData> ActivityRemoved;

        public OfflineHomeRebateActivityData(OfflineHomeRebateEntryState state, Func<bool> hasPlayer)
        {
            this.state = state ?? throw new ArgumentNullException(nameof(state));
            this.hasPlayer = hasPlayer ?? throw new ArgumentNullException(nameof(hasPlayer));
            RefreshRecords(); state.Changed += Updated;
        }
        public bool Owns(OfflineHomeRebateEntryState value) => ReferenceEquals(state, value);
        void RefreshRecords()
        {
            var current = state.Records;
            var removed = records.Keys.Where(value => !current.Contains(value)).ToArray();
            var added = new List<Data>();
            foreach (var row in current)
                if (!records.ContainsKey(row)) {
                    var data = new Data(row, () => state.TryOpen(row.Type, row.Id));
                    records.Add(row, data); added.Add(data);
                }
            ordered = current.Select(value => (IHomeActivityEntryData)records[value]).ToArray();
            foreach (var old in removed) {
                ActivityRemoved?.Invoke(records[old]);
                records[old].Release(); records.Remove(old);
            }
            foreach (var data in added) ActivityAdded?.Invoke(data);
        }
        void Updated() { if (disposed) return; RefreshRecords(); ActivitiesUpdated?.Invoke(); }
        public void Dispose()
        {
            if (disposed) return; disposed = true;
            state.Changed -= Updated;
            ordered = Array.Empty<IHomeActivityEntryData>();
            foreach (var data in records.Values) { ActivityRemoved?.Invoke(data); data.Release(); }
            records.Clear();
            ActivitiesUpdated?.Invoke();
        }
    }
}
