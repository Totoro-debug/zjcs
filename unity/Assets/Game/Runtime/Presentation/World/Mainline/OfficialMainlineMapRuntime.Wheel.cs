using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.Progression;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private OfficialMap11WheelSteleCatalog map11WheelSteleCatalog;
        private GameObject map11WheelDialogRoot;

        private OfficialMap11WheelSteleCatalog LoadMap11WheelSteleCatalog()
        {
            if (map11WheelSteleCatalog == null)
            {
                map11WheelSteleCatalog = Resources.Load<OfficialMap11WheelSteleCatalog>("Map11/Native/wheel-stele-display-catalog");
                if (map11WheelSteleCatalog == null || string.IsNullOrEmpty(map11WheelSteleCatalog.manifest))
                    throw new InvalidOperationException("Verified Map 11 wheel/stele display catalog is absent.");
            }
            return map11WheelSteleCatalog;
        }

        private void RestoreMap11WheelAndSteleStates()
        {
            if (mapClassId != 11 || localSave == null)
                return;

            OfficialMap11WheelSteleCatalog catalog = LoadMap11WheelSteleCatalog();
            if (catalog.wheels != null && localSave.map11WheelStates != null)
            {
                foreach (var ws in localSave.map11WheelStates)
                {
                    if (ws != null && ws.firstSpun && mapEntities.TryGetValue(ws.placementId, out var entity))
                        entity.State = 1;
                }
            }
            if (catalog.steles != null)
            {
                foreach (var stele in catalog.steles)
                {
                    if (localSave.completedEntityPlacements.Contains(stele.placementId)
                        && mapEntities.TryGetValue(stele.placementId, out var entity))
                        entity.State = 1;
                }
            }
        }

        private bool TryInteractMap11Wheel(Map10RuntimeEntity entity)
        {
            if (mapClassId != 11 || entity == null || entity.EntityClassId != 6019)
                return false;

            OfficialMap11WheelSteleCatalog catalog = LoadMap11WheelSteleCatalog();
            var wheel = catalog.FindWheel(entity.PlacementId);
            if (wheel == null)
                return false;

            var ws = FindOrCreateWheelState(entity.PlacementId);
            bool isFirstSpin = !ws.firstSpun && entity.State == 0;
            bool isPublic = regions != null && regions.IsPublicRegion(entity.Region);
            if (!isFirstSpin && !isPublic)
            {
                hud?.ShowOfficialNotice(catalog.Localize("entity_6019_end_tip"));
                return true;
            }

            if (map11WheelDialogRoot != null)
                return true;

            OpenMap11WheelDialog(catalog, entity, wheel);
            return true;
        }

        private void OpenMap11WheelDialog(
            OfficialMap11WheelSteleCatalog catalog,
            Map10RuntimeEntity entity,
            OfficialMap11WheelSteleCatalog.WheelConfig wheel)
        {
            if (catalog.wheelGachaPanelPrefab == null)
                throw new InvalidOperationException("Missing WheelGachaPanel prefab in catalog.");

            map11WheelDialogRoot = Instantiate(catalog.wheelGachaPanelPrefab, hud.ui.OverlayRoot, false);
            map11WheelDialogRoot.SetActive(true);
            var wheelCanvas = map11WheelDialogRoot.GetComponent<Canvas>() ?? map11WheelDialogRoot.AddComponent<Canvas>();
            wheelCanvas.overrideSorting = true;
            wheelCanvas.sortingOrder = 120;
            if (map11WheelDialogRoot.GetComponent<UnityEngine.UI.GraphicRaycaster>() == null)
                map11WheelDialogRoot.AddComponent<UnityEngine.UI.GraphicRaycaster>();
            var view = map11WheelDialogRoot.GetComponent<OfficialWheelGachaDialogView>()
                ?? throw new InvalidOperationException("WheelGachaPanel is missing OfficialWheelGachaDialogView.");

            void RefreshView()
            {
                if (view == null) return;
                var ws = FindOrCreateWheelState(entity.PlacementId);
                var drawn = new HashSet<int>(ws.drawnIndices ?? Array.Empty<int>());
                bool isFirst = !ws.firstSpun && entity.State == 0;
                long tickets = wheel.consumeItemId > 0 ? progressionSave.InventoryCount(wheel.consumeItemId) : 0;

                view.Show(
                    catalog,
                    wheel,
                    drawn,
                    isFirst,
                    tickets,
                    localSave.map11WheelSkipAnimation,
                    onSpinClick: () => HandleMap11WheelSpin(catalog, entity, wheel, view, RefreshView),
                    onSkipChanged: isOn =>
                    {
                        localSave.map11WheelSkipAnimation = isOn;
                        SaveLocalProgress();
                    },
                    onCloseClick: CloseMap11WheelDialog);
            }

            RefreshView();
        }

        private void HandleMap11WheelSpin(
            OfficialMap11WheelSteleCatalog catalog,
            Map10RuntimeEntity entity,
            OfficialMap11WheelSteleCatalog.WheelConfig wheel,
            OfficialWheelGachaDialogView view,
            Action refreshView)
        {
            if (view.IsSpinning || wheel.slots == null)
                return;

            var ws = FindOrCreateWheelState(entity.PlacementId);
            var drawn = new HashSet<int>(ws.drawnIndices ?? Array.Empty<int>());
            var remaining = wheel.slots.Where(s => !drawn.Contains(s.index)).ToArray();
            if (remaining.Length == 0)
            {
                refreshView?.Invoke();
                return;
            }

            bool isFree = (!ws.firstSpun && entity.State == 0)
                || wheel.consumeItemId <= 0 || wheel.consumeCount <= 0;
            if (!isFree)
            {
                long tickets = progressionSave.InventoryCount(wheel.consumeItemId);
                if (tickets < wheel.consumeCount)
                {
                    hud?.ShowOfficialNotice(catalog.Localize("WORLD_WHEEL_GACHA_CONSUME_ITEM_NO_ENOUGH"));
                    return;
                }
            }

            OfficialMap11WheelSteleCatalog.WheelSlot chosen = SelectWheelSlot(wheel, remaining, !ws.firstSpun);
            string receipt = MapReceiptPrefix + slotId + ":wheel:" + entity.PlacementId + ":" + chosen.index;
            long now = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            ProgressionResult result = progressionSave.ApplyInventoryTransaction(receipt, save =>
            {
                if (!isFree)
                {
                    var consumed = OfflineInventoryOperations.Consume(save.Player, wheel.consumeItemId, wheel.consumeCount, now);
                    if (!consumed.IsApplied)
                        throw new InvalidOperationException("Failed to consume wheel ticket.");
                }
                var granted = OfflineInventoryOperations.Grant(save.Player, chosen.itemId, chosen.count, now);
                if (!granted.IsApplied)
                    throw new InvalidOperationException("Failed to grant wheel reward item: " + chosen.itemId);
            });
            if (result.Status == ProgressionResultStatus.InvalidState)
            {
                hud?.ShowOfficialNotice(catalog.Localize("WORLD_WHEEL_GACHA_CONSUME_ITEM_NO_ENOUGH"));
                return;
            }

            bool wasFirstSpin = !ws.firstSpun;
            ws.firstSpun = true;
            ws.drawnIndices = drawn.Append(chosen.index).OrderBy(x => x).ToArray();
            entity.State = 1;
            SaveLocalProgress();

            view.PlaySpinResult(chosen.index, localSave.map11WheelSkipAnimation, catalog, chosen, () =>
            {
                string itemName = catalog.Localize("item_" + chosen.itemId + "_name");
                hud?.ShowOfficialNotice($"获得 {itemName} ×{chosen.count}");
                if (wasFirstSpin)
                {
                    CloseMap11WheelDialog();
                }
                else
                {
                    refreshView?.Invoke();
                }
            });
        }

        private static OfficialMap11WheelSteleCatalog.WheelSlot SelectWheelSlot(
            OfficialMap11WheelSteleCatalog.WheelConfig wheel,
            OfficialMap11WheelSteleCatalog.WheelSlot[] remaining,
            bool isFirstSpin)
        {
            if (isFirstSpin && wheel.firstRewardIndexs != null && wheel.firstRewardIndexs.Length > 0)
            {
                foreach (int forcedIdx in wheel.firstRewardIndexs)
                {
                    var match = remaining.FirstOrDefault(s => s.index == forcedIdx);
                    if (match != null) return match;
                }
            }

            long totalWeight = 0;
            foreach (var s in remaining) totalWeight += Math.Max(1, s.weight);
            long pick = UnityEngine.Random.Range(0, (int)Math.Min(int.MaxValue, totalWeight));
            long running = 0;
            foreach (var s in remaining)
            {
                running += Math.Max(1, s.weight);
                if (pick < running) return s;
            }
            return remaining[remaining.Length - 1];
        }

        private Map11WheelSaveEntry FindOrCreateWheelState(int placementId)
        {
            if (localSave.map11WheelStates == null)
                localSave.map11WheelStates = Array.Empty<Map11WheelSaveEntry>();
            var existing = localSave.map11WheelStates.FirstOrDefault(w => w != null && w.placementId == placementId);
            if (existing != null) return existing;

            existing = new Map11WheelSaveEntry { placementId = placementId, drawnIndices = Array.Empty<int>() };
            localSave.map11WheelStates = localSave.map11WheelStates.Append(existing).ToArray();
            return existing;
        }

        private void CloseMap11WheelDialog()
        {
            if (map11WheelDialogRoot != null)
            {
                Destroy(map11WheelDialogRoot);
                map11WheelDialogRoot = null;
            }
        }
    }
}
