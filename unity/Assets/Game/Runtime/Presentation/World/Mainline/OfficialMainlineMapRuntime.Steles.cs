using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.Progression;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private GameObject map11SteleDialogRoot;

        private bool TryInteractMap11Stele(Map10RuntimeEntity entity)
        {
            if (mapClassId != 11 || entity == null)
                return false;
            if (entity.EntityClassId != 6560 && entity.EntityClassId != 6563 && entity.EntityClassId != 6564)
                return false;

            OfficialMap11WheelSteleCatalog catalog = LoadMap11WheelSteleCatalog();
            var stele = catalog.FindStele(entity.PlacementId);
            if (stele == null)
                return false;

            if (map11SteleDialogRoot != null)
                return true;

            OpenMap11SteleDialog(catalog, entity, stele);
            return true;
        }

        private void OpenMap11SteleDialog(
            OfficialMap11WheelSteleCatalog catalog,
            Map10RuntimeEntity entity,
            OfficialMap11WheelSteleCatalog.SteleConfig stele)
        {
            if (catalog.optionStoryDialogPrefab == null)
                throw new InvalidOperationException("Missing OptionStoryDialog prefab in catalog.");

            map11SteleDialogRoot = Instantiate(catalog.optionStoryDialogPrefab, hud.ui.OverlayRoot, false);
            map11SteleDialogRoot.SetActive(true);
            var steleCanvas = map11SteleDialogRoot.GetComponent<Canvas>() ?? map11SteleDialogRoot.AddComponent<Canvas>();
            steleCanvas.overrideSorting = true;
            steleCanvas.sortingOrder = 120;
            if (map11SteleDialogRoot.GetComponent<UnityEngine.UI.GraphicRaycaster>() == null)
                map11SteleDialogRoot.AddComponent<UnityEngine.UI.GraphicRaycaster>();
            Transform bgTr = map11SteleDialogRoot.transform.Find("Bg");
            if (bgTr != null)
            {
                var bgRect = bgTr as RectTransform;
                if (bgRect != null)
                {
                    bgRect.anchorMin = Vector2.zero;
                    bgRect.anchorMax = Vector2.one;
                    bgRect.offsetMin = Vector2.zero;
                    bgRect.offsetMax = Vector2.zero;
                }
                var bgImg = bgTr.GetComponent<UnityEngine.UI.Image>() ?? bgTr.gameObject.AddComponent<UnityEngine.UI.Image>();
                bgImg.color = new Color(0f, 0f, 0f, 0.85f);
                bgImg.raycastTarget = true;
            }
            var view = map11SteleDialogRoot.GetComponent<OfficialOptionStoryDialogView>()
                ?? throw new InvalidOperationException("OptionStoryDialog is missing OfficialOptionStoryDialogView.");

            GameObject itemAwardIconPrefab = Resources.Load<GameObject>("Map11/UI/ItemIconDefault");
            bool isReview = entity.State != 0 || localSave.completedEntityPlacements.Contains(stele.placementId);

            // Per official StageOptionStoryTouchUI: start at root in review mode, or resume latest recorded story node.
            int currentStoryId = stele.storyKey;
            if (!isReview)
            {
                var savedEntry = FindSteleChoiceEntry(stele.storyKey);
                if (savedEntry?.nodes != null && savedEntry.nodes.Length > 0)
                {
                    int lastStoryId = savedEntry.nodes[savedEntry.nodes.Length - 1].storyId;
                    if (catalog.FindStoryNode(lastStoryId) != null)
                        currentStoryId = lastStoryId;
                }
            }

            void RenderCurrent()
            {
                if (view == null) return;
                var node = catalog.FindStoryNode(currentStoryId);
                if (node == null)
                {
                    CloseMap11SteleDialog();
                    return;
                }

                int selectedIdx = FindSteleOptionChoice(stele.storyKey, currentStoryId);
                var rewards = new List<(Sprite itemSprite, Sprite qualitySprite, int count)>();
                if (node.nodeType == 1 && !isReview && stele.rewards != null)
                {
                    int subRank = progression.Player.SubRank;
                    foreach (var r in stele.rewards)
                    {
                        int count = catalog.ScaleSteleRewardCount(r, subRank);
                        rewards.Add((catalog.FindItemSprite(r.itemId), catalog.FindQualitySprite(r.quality), count));
                    }
                }

                view.Render(
                    catalog,
                    node,
                    selectedIdx,
                    isReview,
                    rewards,
                    itemAwardIconPrefab,
                    optIndex =>
                    {
                        if (node.options == null || optIndex < 0 || optIndex >= node.options.Length)
                            return;
                        var opt = node.options[optIndex];
                        switch (opt.resultType)
                        {
                            case 0: // Next
                                currentStoryId = opt.param;
                                RenderCurrent();
                                break;
                            case 1: // Restart
                                currentStoryId = stele.storyKey;
                                RenderCurrent();
                                break;
                            case 2: // Record
                                RecordSteleChoice(stele.storyKey, currentStoryId, optIndex);
                                RenderCurrent();
                                break;
                            case 3: // GetAward
                                GrantSteleRewardsAndComplete(catalog, entity, stele);
                                break;
                            case 4: // End
                            default:
                                CloseMap11SteleDialog();
                                break;
                        }
                    },
                    onClose: CloseMap11SteleDialog);
            }

            RenderCurrent();
        }

        private void GrantSteleRewardsAndComplete(
            OfficialMap11WheelSteleCatalog catalog,
            Map10RuntimeEntity entity,
            OfficialMap11WheelSteleCatalog.SteleConfig stele)
        {
            if (entity.State == 0 && stele.rewards != null && stele.rewards.Length > 0)
            {
                string receipt = MapReceiptPrefix + slotId + ":stele:" + entity.PlacementId;
                long now = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                int subRank = progression.Player.SubRank;
                var notices = new List<string>(stele.rewards.Length);

                ProgressionResult result = progressionSave.ApplyInventoryTransaction(receipt, save =>
                {
                    foreach (var r in stele.rewards)
                    {
                        int count = catalog.ScaleSteleRewardCount(r, subRank);
                        var granted = OfflineInventoryOperations.Grant(save.Player, r.itemId, count, now);
                        if (!granted.IsApplied)
                            throw new InvalidOperationException("Failed to grant stele reward item: " + r.itemId);
                    }
                });
                if (result.Status != ProgressionResultStatus.InvalidState)
                {
                    foreach (var r in stele.rewards)
                    {
                        int count = catalog.ScaleSteleRewardCount(r, subRank);
                        notices.Add(catalog.Localize("item_" + r.itemId + "_name") + " ×" + count);
                    }
                    if (notices.Count > 0)
                        hud?.ShowOfficialNotice("获得 " + string.Join("、", notices));
                }
            }

            entity.State = 1;
            CompleteEntity(entity);
            CloseMap11SteleDialog();
        }

        private Map11SteleChoiceEntry FindSteleChoiceEntry(int storyKey)
            => localSave?.map11SteleChoices?.FirstOrDefault(e => e != null && e.storyKey == storyKey);

        private int FindSteleOptionChoice(int storyKey, int storyId)
        {
            var entry = FindSteleChoiceEntry(storyKey);
            var node = entry?.nodes?.FirstOrDefault(n => n != null && n.storyId == storyId);
            return node != null ? node.optionIndex : -1;
        }

        private void RecordSteleChoice(int storyKey, int storyId, int optionIndex)
        {
            if (localSave.map11SteleChoices == null)
                localSave.map11SteleChoices = Array.Empty<Map11SteleChoiceEntry>();
            var entry = FindSteleChoiceEntry(storyKey);
            if (entry == null)
            {
                entry = new Map11SteleChoiceEntry { storyKey = storyKey, nodes = Array.Empty<Map11SteleChoiceNode>() };
                localSave.map11SteleChoices = localSave.map11SteleChoices.Append(entry).ToArray();
            }
            var existing = entry.nodes?.FirstOrDefault(n => n != null && n.storyId == storyId);
            if (existing != null)
                existing.optionIndex = optionIndex;
            else
                entry.nodes = (entry.nodes ?? Array.Empty<Map11SteleChoiceNode>())
                    .Append(new Map11SteleChoiceNode { storyId = storyId, optionIndex = optionIndex })
                    .ToArray();
            SaveLocalProgress();
        }

        private void CloseMap11SteleDialog()
        {
            if (map11SteleDialogRoot != null)
            {
                Destroy(map11SteleDialogRoot);
                map11SteleDialogRoot = null;
            }
        }
    }
}
