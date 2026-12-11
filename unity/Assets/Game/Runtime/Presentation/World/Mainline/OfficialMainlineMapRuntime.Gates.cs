using System;
using System.IO;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.HomeTaskUI;
using Zjcs.Offline.World;
using Zjcs.Official.World;
using TaskUI = Zjcs.Official.HomeTaskUI;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private OfficialMap11GateCatalog map11GateCatalog;
        private GameObject map11GateDialogRoot;

        private OfficialMap11GateCatalog LoadMap11GateCatalog()
        {
            if (map11GateCatalog == null)
            {
                map11GateCatalog = Resources.Load<OfficialMap11GateCatalog>("Map11/Native/gate-display-catalog");
                if (map11GateCatalog == null || string.IsNullOrEmpty(map11GateCatalog.manifest))
                    throw new InvalidOperationException("Verified Map 11 gate display catalog is absent.");
            }
            return map11GateCatalog;
        }

        private void ApplyMap11GateGroundOverlays()
        {
            if (mapClassId != 11 || localSave == null || !(session?.Movement is OfficialMapGroundRules movement))
                return;
            OfficialMap11GateCatalog catalog = LoadMap11GateCatalog();
            if (catalog.rules == null) return;
            foreach (OfficialMap11GateCatalog.GateRule rule in catalog.rules)
            {
                if (!mapEntities.TryGetValue(rule.placementId, out Map10RuntimeEntity entity))
                    continue;
                if (localSave.completedEntityPlacements.Contains(rule.placementId)
                    || (rule.gateKind == OfficialMap11GateKind.PropStandard
                        && localSave.completedRoadblockPlacements.Contains(rule.placementId)))
                    entity.State = 1;
                ApplyMap11GateCells(movement, entity, rule);
            }
        }

        private void ApplyMap11GateOverlayForPlacement(OfficialMapGroundRules movement, Map10RuntimeEntity entity)
        {
            if (mapClassId != 11 || movement == null || entity == null) return;
            OfficialMap11GateCatalog.GateRule rule = LoadMap11GateCatalog().FindRule(entity.PlacementId);
            if (rule != null)
                ApplyMap11GateCells(movement, entity, rule);
        }

        private static void ApplyMap11GateCells(
            OfficialMapGroundRules movement, Map10RuntimeEntity entity, OfficialMap11GateCatalog.GateRule rule)
        {
            OfficialMap11GateCatalog.OffsetCell[] cells = entity.State == 0
                ? rule.blockedBodyCells
                : rule.baseBodyCells;
            if (cells == null) return;
            for (int i = 0; i < cells.Length; i++)
            {
                long overlayId = (11L << 56) | ((long)rule.placementId << 16) | (uint)i;
                movement.RemoveOverlay(overlayId);
                movement.AddOverlay(
                    overlayId,
                    new MapGridPoint(entity.Grid.X + cells[i].x, entity.Grid.Y + cells[i].y),
                    cells[i].groundType,
                    true);
            }
        }

        private bool TryInteractMap11Gate(Map10RuntimeEntity entity)
        {
            if (mapClassId != 11 || entity == null) return false;
            OfficialMap11GateCatalog catalog = LoadMap11GateCatalog();
            OfficialMap11GateCatalog.GateRule rule = catalog.FindRule(entity.PlacementId);
            if (rule == null || rule.gateKind == OfficialMap11GateKind.PropStandard)
                return false;

            if (entity.State != 0)
                return true;

            if (map11GateDialogRoot != null)
                return true;

            switch (rule.gateKind)
            {
                case OfficialMap11GateKind.Rank:
                    OpenMap11RankGateDialog(catalog, entity, rule);
                    return true;
                case OfficialMap11GateKind.CombatRating:
                    OpenMap11CombatRatingGateDialog(catalog, entity, rule);
                    return true;
                case OfficialMap11GateKind.SubmitItem:
                    OpenMap11SubmitGateDialog(catalog, entity, rule);
                    return true;
                default:
                    throw new InvalidDataException("Unsupported Map 11 gate kind: " + rule.gateKind);
            }
        }

        private void OpenMap11RankGateDialog(
            OfficialMap11GateCatalog catalog, Map10RuntimeEntity entity, OfficialMap11GateCatalog.GateRule rule)
        {
            GameObject prefab = Resources.Load<GameObject>("Map11/UI/RoadblockRankStageDialog");
            if (prefab == null) throw new InvalidOperationException("Missing Map11/UI/RoadblockRankStageDialog prefab.");
            map11GateDialogRoot = Instantiate(prefab, hud.ui.OverlayRoot, false);
            var view = map11GateDialogRoot.GetComponent<OfficialRoadblockRankDialogView>()
                ?? throw new InvalidOperationException("RoadblockRankStageDialog is missing OfficialRoadblockRankDialogView.");

            int playerSubRank = progression.Player.SubRank;
            view.Show(
                catalog,
                rule,
                playerSubRank,
                onUnlock: () =>
                {
                    if (progression.Player.SubRank < rule.targetSubRank)
                    {
                        hud.ShowOfficialNotice(catalog.Localize("ui_subrank_limit"));
                        return;
                    }
                    UnlockMap11Gate(entity, rule, "RankDoorActive");
                },
                onLimitTip: () => hud.ShowOfficialNotice(catalog.Localize("ui_subrank_limit")),
                onClose: CloseMap11GateDialog);
        }

        private void OpenMap11CombatRatingGateDialog(
            OfficialMap11GateCatalog catalog, Map10RuntimeEntity entity, OfficialMap11GateCatalog.GateRule rule)
        {
            GameObject prefab = Resources.Load<GameObject>("Map11/UI/RoadblockCombatRatingDialog");
            if (prefab == null) throw new InvalidOperationException("Missing Map11/UI/RoadblockCombatRatingDialog prefab.");
            map11GateDialogRoot = Instantiate(prefab, hud.ui.OverlayRoot, false);
            var view = map11GateDialogRoot.GetComponent<OfficialRoadblockCombatRatingDialogView>()
                ?? throw new InvalidOperationException("RoadblockCombatRatingDialog is missing OfficialRoadblockCombatRatingDialogView.");

            long combatRating = progression.EvaluateProps(DateTimeOffset.UtcNow.ToUnixTimeSeconds()).CombatRating;
            fastStageRankData ??= OfflineHomeTaskMapData.LoadDefault();
            bool rankSuppressed = fastStageRankData.CalcRankSuppression(
                (TaskUI.SubRank)progression.Player.SubRank, (TaskUI.SubRank)rule.regionSubRank) > 0;

            view.Show(
                catalog,
                rule,
                combatRating,
                rankSuppressed,
                onUnlock: () =>
                {
                    long liveCr = progression.EvaluateProps(DateTimeOffset.UtcNow.ToUnixTimeSeconds()).CombatRating;
                    bool liveSupp = fastStageRankData.CalcRankSuppression(
                        (TaskUI.SubRank)progression.Player.SubRank, (TaskUI.SubRank)rule.regionSubRank) > 0;
                    if (!liveSupp && liveCr < rule.targetCombatRating)
                    {
                        hud.ShowOfficialNotice(catalog.Localize("ui_unlock_condition_limit_tip"));
                        return;
                    }
                    UnlockMap11Gate(entity, rule, "CombatDoorActive");
                },
                onLimitTip: () => hud.ShowOfficialNotice(catalog.Localize("ui_unlock_condition_limit_tip")),
                onClose: CloseMap11GateDialog);
        }

        private void OpenMap11SubmitGateDialog(
            OfficialMap11GateCatalog catalog, Map10RuntimeEntity entity, OfficialMap11GateCatalog.GateRule rule)
        {
            GameObject prefab = Resources.Load<GameObject>("Map11/UI/RoadblockSubmitDialog");
            if (prefab == null) throw new InvalidOperationException("Missing Map11/UI/RoadblockSubmitDialog prefab.");
            map11GateDialogRoot = Instantiate(prefab, hud.ui.OverlayRoot, false);
            var view = map11GateDialogRoot.GetComponent<OfficialRoadblockSubmitDialogView>()
                ?? throw new InvalidOperationException("RoadblockSubmitDialog is missing OfficialRoadblockSubmitDialogView.");

            int ownedCount = (int)progressionSave.InventoryCount(rule.costItemId);
            view.Show(
                catalog,
                rule,
                ownedCount,
                onUnlock: () =>
                {
                    if (rule.costItemAmount > 0)
                    {
                        string eventId = MapReceiptPrefix + slotId + ":gate-submit:" + entity.PlacementId;
                        var result = progressionSave.ConsumeItemForMapGate(
                            rule.costItemId,
                            rule.costItemAmount,
                            DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
                            eventId);
                        if (result.Status == Zjcs.Offline.Progression.ProgressionResultStatus.InvalidState)
                        {
                            hud.ShowOfficialNotice(catalog.Localize("ui_unlock_item_limit_tip"));
                            return;
                        }
                    }
                    UnlockMap11Gate(entity, rule, "CombatDoorActive");
                },
                onLimitTip: () => hud.ShowOfficialNotice(catalog.Localize("ui_unlock_item_limit_tip")),
                onClose: CloseMap11GateDialog);
        }

        private void UnlockMap11Gate(
            Map10RuntimeEntity entity, OfficialMap11GateCatalog.GateRule rule, string optionalStoryKey)
        {
            if (entity == null || entity.State != 0)
            {
                CloseMap11GateDialog();
                return;
            }
            entity.State = 1;
            CompleteEntity(entity);
            if (session?.Movement is OfficialMapGroundRules movement)
                ApplyMap11GateCells(movement, entity, rule);
            CloseMap11GateDialog();
        }

        private void CloseMap11GateDialog()
        {
            if (map11GateDialogRoot != null)
            {
                Destroy(map11GateDialogRoot);
                map11GateDialogRoot = null;
            }
        }
    }
}
