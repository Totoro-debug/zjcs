using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.Home;
using Zjcs.Official.HomeEntityBindings;
using Zjcs.Official.HomeRandomRewardItems;

namespace Zjcs.Offline.HomeRandomRewards
{
    // The native host owns its models. This adapter owns only observation of the
    // real local save and the request/commit boundary used by that host.
    public sealed class OfflineHomeRandomRewardBindings : IHomeRandomRewardServices, IDisposable
    {
        readonly Func<OfflineHomeIncomeSession> session;
        readonly Func<GameObject, Transform, bool, GameObject> instantiate;
        readonly Action<List<HomeRandomRewardSlotData>> slotData;
        readonly Func<Action<HomeEntityData>, IDisposable> entityAdded;
        readonly Action afterClaim;
        readonly Action<Exception> reportFailure;
        readonly Dictionary<int, int> observed = new Dictionary<int, int>();
        OfflineHomeIncomeSession observedSession;
        OfflineHomeSave observedSave;
        Action<int> generated;
        Action homeChanged;
        bool disposed;

        public OfflineHomeRandomRewardBindings(Func<OfflineHomeIncomeSession> session,
            Func<GameObject, Transform, bool, GameObject> instantiate, Func<int, int, int> visualRandom,
            Action<List<HomeRandomRewardSlotData>> slotData,
            Func<Action<HomeEntityData>, IDisposable> entityAdded, Action afterClaim = null,
            Action<Exception> reportFailure = null)
        {
            this.session = session ?? throw new ArgumentNullException(nameof(session));
            this.instantiate = instantiate ?? throw new ArgumentNullException(nameof(instantiate));
            RandomRange = visualRandom ?? throw new ArgumentNullException(nameof(visualRandom));
            this.slotData = slotData ?? throw new ArgumentNullException(nameof(slotData));
            this.entityAdded = entityAdded ?? throw new ArgumentNullException(nameof(entityAdded));
            this.afterClaim = afterClaim;
            this.reportFailure = reportFailure;
            Capture();
        }

        public bool InMyHome => true;
        public Func<int, int, int> RandomRange { get; }

        public bool TryGetRewardItem(int slot, out int itemId)
        {
            RequireAlive();
            var reward = Current.RandomRewards.FirstOrDefault(value => value.Slot == slot && value.ItemId > 0 && value.Count > 0);
            itemId = reward?.ItemId ?? 0;
            return reward != null;
        }

        // Call after the owner's normal local-time advance. Save identity avoids
        // scanning a dormant frame; changes are notified only after disk commit.
        public void Synchronize()
        {
            RequireAlive();
            var current = Current;
            if (ReferenceEquals(observedSave, current.Save) && ReferenceEquals(observedSession, current)) return;
            var next = Snapshot(current);
            bool rebuild = !ReferenceEquals(observedSession, current)
                || observed.Any(pair => !next.TryGetValue(pair.Key, out var item) || item != pair.Value);
            var additions = next.Keys.Where(slot => !observed.ContainsKey(slot)).ToArray();
            Capture(current, next);
            if (rebuild) homeChanged?.Invoke();
            else foreach (int slot in additions) generated?.Invoke(slot);
        }

        public void NotifyHomeChanged()
        {
            RequireAlive();
            Capture();
            homeChanged?.Invoke();
        }

        public IDisposable SubscribeRewardGenerated(Action<int> callback)
        {
            RequireAlive(); generated += callback;
            return new Subscription(() => generated -= callback);
        }
        public IDisposable SubscribePostHomeChange(Action callback)
        {
            RequireAlive(); homeChanged += callback;
            return new Subscription(() => homeChanged -= callback);
        }
        public IDisposable SubscribeEntityDataAdded(Action<HomeEntityData> callback)
        {
            RequireAlive(); return entityAdded(callback);
        }
        public void GetSlotData(List<HomeRandomRewardSlotData> destination)
        {
            RequireAlive(); slotData(destination);
        }
        public GameObject Instantiate(GameObject prefab, Transform parent, bool worldPositionStays)
        {
            RequireAlive(); return instantiate(prefab, parent, worldPositionStays);
        }

        public void Claim(List<int> slots, Action<int> completed)
        {
            RequireAlive();
            if (completed == null) throw new ArgumentNullException(nameof(completed));
            if (slots == null || slots.Count == 0 || slots.Distinct().Count() != slots.Count)
            { completed(1); return; }
            bool claimed;
            try
            {
                claimed = Current.CollectRandomRewards(slots, "home:native-reward:" + Guid.NewGuid().ToString("N"));
            }
            catch (IOException failure)
            {
                completed(1); reportFailure?.Invoke(failure); return;
            }
            catch (UnauthorizedAccessException failure)
            {
                completed(1); reportFailure?.Invoke(failure); return;
            }
            if (!claimed)
            {
                bool gone = slots.All(slot => !Current.RandomRewards.Any(value => value.Slot == slot && value.ItemId > 0));
                completed(gone ? 1158 : 1);
                return;
            }
            // The original host must run its disappearance branch against the
            // committed data before downstream inventory transfer is attempted.
            Capture();
            completed(0);
            afterClaim?.Invoke();
        }

        OfflineHomeIncomeSession Current => session() ?? throw new InvalidOperationException("Bind the actual local home session.");
        static Dictionary<int, int> Snapshot(OfflineHomeIncomeSession owner)
            => owner.RandomRewards.Where(value => value.ItemId > 0 && value.Count > 0)
                .ToDictionary(value => value.Slot, value => value.ItemId);
        void Capture() { var current = Current; Capture(current, Snapshot(current)); }
        void Capture(OfflineHomeIncomeSession current, Dictionary<int, int> snapshot)
        {
            observed.Clear(); foreach (var pair in snapshot) observed.Add(pair.Key, pair.Value);
            observedSession = current; observedSave = current.Save;
        }
        void RequireAlive() { if (disposed) throw new ObjectDisposedException(nameof(OfflineHomeRandomRewardBindings)); }
        public void Dispose()
        {
            if (disposed) return;
            disposed = true; generated = null; homeChanged = null; observed.Clear();
            observedSave = null; observedSession = null;
        }
        sealed class Subscription : IDisposable
        {
            Action release;
            public Subscription(Action release) { this.release = release; }
            public void Dispose() { var action = release; release = null; action?.Invoke(); }
        }
    }
}
