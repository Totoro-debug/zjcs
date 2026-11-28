using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEngine;
using Zjcs.Official.TreasureCultivation;

namespace Zjcs.Offline.Progression
{
    public sealed partial class OfflineTreasureService
    {
        [Serializable] private sealed class BatchItemDefinition {public int ClassId, ItemType, ElementType;}
        [Serializable] private sealed class BatchDefinition {public BatchItemDefinition[] Items;}
        private BatchDefinition batchDefinition;

        public event Action<List<(TreasureItem, int)>, TreasureOperationType> OnTreasureListChanged;

        public TreasureCultivationResult FastActivateTreasures(int element, string receipt, long nowUnixSeconds)
            => CultivateBatch(element, receipt, nowUnixSeconds, false);

        public TreasureCultivationResult FastPromoteTreasures(int element, string receipt, long nowUnixSeconds)
            => CultivateBatch(element, receipt, nowUnixSeconds, true);

        private TreasureCultivationResult CultivateBatch(int element, string receipt, long nowUnixSeconds, bool promotion)
        {
            if (string.IsNullOrWhiteSpace(receipt) || receipt.Length > 160
                || nowUnixSeconds < 0 || nowUnixSeconds > 253402300799L
                || !catalog.Settings.TreasureSlotElementTypes.Contains(element))
                return new TreasureCultivationResult(ProgressionResultStatus.InvalidState,
                    message: "A transaction receipt, valid Unix time and original element are required.");

            var payment = new Dictionary<int, long>();
            var changes = new List<(int, int)>();
            BatchResponsePlayer response = null;
            bool empty = false;
            ProgressionResult committed;
            try
            {
                session.Reload();
                if (session.Save.Player.AppliedInventoryEventIds.Contains(receipt))
                    return new TreasureCultivationResult(ProgressionResultStatus.Unchanged);
                if (batchDefinition == null)
                {
                    var asset = Resources.Load<TextAsset>("Treasure/treasure-panel-catalog");
                    if (!asset) throw new InvalidOperationException("Original treasure item order is unavailable.");
                    batchDefinition = JsonUtility.FromJson<BatchDefinition>(asset.text);
                    if (batchDefinition?.Items == null) throw new FormatException("Original treasure item order is invalid.");
                }
                committed = session.ApplyInventoryTransaction(receipt, next =>
                {
                    var player = new TransactionPlayer(this, next.Player, nowUnixSeconds);
                    foreach (var definition in batchDefinition.Items)
                    {
                        if (definition.ItemType != 305 || definition.ElementType != element) continue;
                        int id = definition.ClassId;
                        var rule = catalog.GetTreasure(id);
                        if (rule == null) throw new InvalidOperationException("Original batch treasure rule is unavailable: " + id);
                        if (promotion)
                        {
                            int count = 0;
                            while (true)
                            {
                                var item = player.GetItemById(id);
                                if (item?.State == null || item.State.Star >= rule.UpgradeMaxStar) break;
                                int error = PlanCultivation(next.Player, id, nowUnixSeconds, Cultivation.Upgrade,
                                    false, false, SilentTreasureNotifications.Instance, out var costs, false);
                                if (error != 0) break;
                                AddBatchCosts(payment, costs);count++;
                            }
                            if (count > 0) changes.Add((id, count));
                        }
                        else
                        {
                            var operation = player.HasItem(id, 1) ? Cultivation.Activate : Cultivation.Merge;
                            int error = PlanCultivation(next.Player, id, nowUnixSeconds, operation,
                                false, false, SilentTreasureNotifications.Instance, out var costs, false);
                            if (error != 0) continue;
                            AddBatchCosts(payment, costs);changes.Add((id, 0));
                        }
                    }
                    if (changes.Count == 0)
                    {
                        empty = true;
                        throw new InvalidOperationException("No eligible treasure in the current element.");
                    }
                    // The durable clone contains final state. Original response methods operate on their own
                    // item wrappers and queue notifications; observers are called only after the one commit.
                    var snapshots = changes.ToDictionary(row => row.Item1, row => SnapshotItem(next.Player, row.Item1));
                    if (promotion) foreach (var row in changes) snapshots[row.Item1].State.Star -= row.Item2;
                    response = new BatchResponsePlayer(this, snapshots);
                    if (promotion) OfficialTreasureBatchResponses.ApplyPromotion(response, changes);
                    else OfficialTreasureBatchResponses.ApplyActivation(response, changes.Select(row => row.Item1).ToList());
                });
            }
            catch (IOException error)
            { return new TreasureCultivationResult(ProgressionResultStatus.InvalidState, message: error.Message); }
            catch (UnauthorizedAccessException error)
            { return new TreasureCultivationResult(ProgressionResultStatus.InvalidState, message: error.Message); }
            if (empty) return new TreasureCultivationResult(ProgressionResultStatus.Unchanged);
            if (!committed.IsApplied) return new TreasureCultivationResult(committed.Status, message: committed.Message);
            response.Deliver();
            return new TreasureCultivationResult(committed.Status, 0, costs: payment);
        }

        private static void AddBatchCosts(Dictionary<int, long> total, Dictionary<int, long> costs)
        {
            foreach (var row in costs)
                total[row.Key] = checked((total.TryGetValue(row.Key, out long previous) ? previous : 0) + row.Value);
        }

        private sealed class SilentTreasureNotifications : ITreasureTransitionNotifications
        {
            internal static readonly SilentTreasureNotifications Instance = new SilentTreasureNotifications();
            public void Active(TreasureItem item) { }
            public void Refresh(TreasureItem item, bool isNew) { }
            public void UpgradeStar(TreasureItem item, int previous, int current) { }
        }

        private sealed class BatchResponsePlayer : ITreasureBatchResponsePlayer
        {
            private readonly OfflineTreasureService owner;
            private readonly Dictionary<int, TreasureItem> items;
            private readonly List<Action> pending = new List<Action>();
            private readonly OfficialTreasureStateTransitions transitions = new OfficialTreasureStateTransitions(SilentTreasureNotifications.Instance);
            internal BatchResponsePlayer(OfflineTreasureService owner, Dictionary<int, TreasureItem> items)
            { this.owner = owner; this.items = items; }
            public TreasureItem GetItemById(int id) => items.TryGetValue(id, out var item) ? item : null;
            public void TreasureActivateWithoutNortify(TreasureItem item) => transitions.TreasureActivateWithoutNortify(item);
            public void UpgradeTreasureStarWithoutNortify(TreasureItem item, int count) => transitions.UpgradeTreasureStarWithoutNortify(item, count);
            public void FireOnTreasureRefresh(TreasureItem item, bool isNew) => pending.Add(() => owner.OnTreasureRefresh?.Invoke(item, isNew));
            public void FireOnTreasureListChanged(List<(TreasureItem, int)> rows, TreasureOperationType operation)
                => pending.Add(() => owner.OnTreasureListChanged?.Invoke(rows, operation));
            internal void Deliver() { foreach (var notification in pending) notification(); }
        }
    }
}
