using System;
using System.Collections.Generic;
using System.Linq;
using Zjcs.Official.HomeFunctionMenuUI;
using Zjcs.Official.HomeHudUI;
using Zjcs.Official.HomeMainUiControls;

namespace Zjcs.Offline.HomeRebateEntries
{
    // Menu, recommendation and original billboard consumers share these records.
    // Only the existing condition owner evaluates personal player predicates.
    public sealed class OfflineHomeRebateEntryState : IDisposable
    {
        public sealed class Record : IHomeMenuActivityEntryData
        {
            internal OfflineHomeRebateEntryConfiguration.Entry Definition;
            public ActivityEntryType Type => Definition.Type;
            public int Id => Definition.Id;
            public int Order => Definition.Order;
            public int Category => Definition.Category;
            public bool HasBanner => Definition.HasBanner;
            public string PrefabPath => Definition.PrefabPath;
            public DateTime? EndDateTime => null;
            public bool HasRedDot => Type == ActivityEntryType.PayRebate;
        }
        readonly OfflineHomeRebateEntryConfiguration configuration;
        readonly IHomeMainUiConditions conditions;
        readonly Func<bool> current, pending;
        readonly Action<ActivityEntryType> open;
        readonly Dictionary<int,IHomeHudCondition> personal = new Dictionary<int,IHomeHudCondition>();
        readonly Dictionary<ActivityEntryType,Record> records = new Dictionary<ActivityEntryType,Record>();
        bool disposed;
        public event Action<Record> Opened, Closed;
        public event Action Changed;
        public IReadOnlyList<Record> Records => Array.AsReadOnly(records.Values.OrderBy(row => row.Order).ToArray());

        public OfflineHomeRebateEntryState(IHomeMainUiConditions conditions, Func<bool> current,
            Func<bool> pending, Action<ActivityEntryType> open, OfflineHomeRebateEntryConfiguration configuration = null)
        {
            this.conditions = conditions ?? throw new ArgumentNullException(nameof(conditions));
            this.current = current ?? throw new ArgumentNullException(nameof(current));
            this.pending = pending ?? throw new ArgumentNullException(nameof(pending));
            this.open = open ?? throw new ArgumentNullException(nameof(open));
            this.configuration = configuration ?? new OfflineHomeRebateEntryConfiguration();
            try {
                foreach (int id in this.configuration.Entries.SelectMany(row => row.PersonalConditionIds).Distinct()) {
                    var condition = conditions.GetCondition(id) ?? throw new InvalidOperationException("Original rebate personal condition is unavailable: " + id);
                    personal.Add(id,condition);
                }
                foreach (var condition in personal.Values) conditions.ConditionHandler.Register(condition,Refresh);
                Refresh();
            }
            catch { Dispose(); throw; }
        }
        bool Available(OfflineHomeRebateEntryConfiguration.Entry entry)
            => !disposed && current() && entry.IsShow && entry.PersonalConditionIds.All(id => conditions.IsMet(personal[id]))
                && (entry.Type == ActivityEntryType.TopUpRebate || pending());
        public bool CanOpen(ActivityEntryType type, int id = 0)
            => configuration.Entries.Any(row => row.Type == type && row.Id == id && Available(row));
        public bool TryOpen(ActivityEntryType type, int id = 0)
        {
            Refresh();
            if (!CanOpen(type,id)) return false;
            open(type); return true;
        }
        // Forward a committed commerce update here; condition updates already
        // arrive through the same native map/level condition subscriptions.
        public void Refresh()
        {
            if (disposed) return;
            var visible = configuration.Entries.Where(Available).ToArray();
            var removed = records.Values.Where(row => !visible.Any(entry => entry.Type == row.Type)).ToArray();
            var added = visible.Where(entry => !records.ContainsKey(entry.Type)).Select(entry => new Record { Definition = entry }).ToArray();
            foreach (var row in removed) records.Remove(row.Type);
            foreach (var row in added) records.Add(row.Type,row);
            foreach (var row in removed) Closed?.Invoke(row);
            foreach (var row in added) Opened?.Invoke(row);
            if (removed.Length != 0 || added.Length != 0) Changed?.Invoke();
        }
        public void Dispose()
        {
            if (disposed) return; disposed = true;
            foreach (var condition in personal.Values) conditions.ConditionHandler.Deregister(condition,Refresh);
            personal.Clear();
            var removed = records.Values.ToArray(); records.Clear();
            foreach (var row in removed) Closed?.Invoke(row);
            if (removed.Length != 0) Changed?.Invoke();
            Opened = Closed = null; Changed = null;
        }
    }
}
