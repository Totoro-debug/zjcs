using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.World;

namespace Zjcs.Presentation.Home
{
    public sealed partial class DailyDungeonResultPanelAdapter : MonoBehaviour, LoopScrollDataSource
    {
        private sealed class RewardDisplayRow
        {
            public int ItemId;
            public long Count;
        }

        private HomeFeatureRuntime host;
        private Action<GameObject> bindPlayerUi;
        private DailyDungeonUiBindingModule uiBindings;
        private DailyDungeonSettlementHudModel model;
        private Action close;
        private Transform rewardGrid;
        private Zjcs.Official.BattleResultUI.AwardLoopScrollRect rewardScroll;
        private readonly List<RewardDisplayRow> rewardRows = new List<RewardDisplayRow>();
        private readonly Queue<GameObject> waitingRewards = new Queue<GameObject>();
        private Coroutine rewardRoutine;
        private DungeonOfficialAwardContentBinding awardTiming;
        private Zjcs.Official.WorldUI.WorldWindowBlurMask mask;
        private PartnerWindowBlurCapture blur;
        private DailyDungeonResultPlayerRowAdapter playerRow;

        public static DailyDungeonResultPanelAdapter Create(GameObject prefab, Transform parent,
            DailyDungeonUiBindingModule bindings, Action<GameObject> bindPlayer)
        {
            if (prefab == null) throw new ArgumentNullException(nameof(prefab));
            if (parent == null) throw new ArgumentNullException(nameof(parent));
            if (bindings == null) throw new ArgumentNullException(nameof(bindings));
            if (bindPlayer == null) throw new ArgumentNullException(nameof(bindPlayer));

            var staging = new GameObject("DailyDungeonResultStaging", typeof(RectTransform));
            staging.SetActive(false);
            GameObject instance = UnityEngine.Object.Instantiate(prefab, staging.transform, false);
            instance.SetActive(false);
            foreach (MonoBehaviour component in instance.GetComponentsInChildren<MonoBehaviour>(true))
            {
                if (component == null) continue;
                string typeName = component.GetType().Name;
                if (typeName == "GameEndPanelBase")
                    component.enabled = false;
            }
            var storyNodes = new Zjcs.Official.StoryNodes.StoryNodeRegisterMgr();
            foreach (var registry in instance.GetComponentsInChildren<Zjcs.Official.StoryNodes.StoryNodeRegister>(true))
                registry.NodeRegisterManager = storyNodes;
            foreach (var music in instance.GetComponentsInChildren<Zjcs.Official.WorldWindowBgm.PopupWindowBgmController>(true))
                music.BgmManager = Zjcs.Offline.BattleNativePlayables.OfflineBattleWwiseRuntime.WindowMusicManager();
            DailyDungeonResultPanelAdapter adapter = instance.GetComponent<DailyDungeonResultPanelAdapter>();
            if (adapter == null)
            {
                UnityEngine.Object.Destroy(staging);
                UnityEngine.Object.Destroy(instance);
                throw new InvalidOperationException("Official daily dungeon result adapter binding is missing.");
            }
            instance.transform.SetParent(parent, false);
            adapter.uiBindings = bindings;
            adapter.bindPlayerUi = bindPlayer;
            instance.GetComponent<Zjcs.Official.WorldUI.WorldPopupWindow>().WindowName = "Fight/GameEndPanelDailyDungeon";
            bindings.Apply(instance, "GameEndPanelDailyDungeon");
            UnityEngine.Object.Destroy(staging);
            return adapter;
        }

        public void Configure(DailyDungeonSettlementHudModel settlement, HomeFeatureRuntime runtime,
            Zjcs.Offline.World.DailyDungeonPendingClaimSave pending,
            Zjcs.Offline.DungeonSettlementUI.IDailyDungeonClaimWindows windows, Action closeAction)
        {
            model = settlement ?? throw new ArgumentNullException(nameof(settlement));
            host = runtime ?? throw new ArgumentNullException(nameof(runtime));
            close = closeAction;
            host.BindDailyDungeonClaimControl(CostMoneyContent, pending, windows);

            BindOfficialView();
            ShowPreviewRewards();
            BindButtons();
            host.StartCoroutine(ShowWindow());
        }

        private IEnumerator ShowWindow()
        {
            var assets = Zjcs.Offline.PartnersUI.OfficialPartnerFriendshipWindowAssetCatalog.LoadDefault();
            blur = host.gameObject.AddComponent<PartnerWindowBlurCapture>();
            blur.Initialize(assets.BlurMaterial);
            var staging = new GameObject("Daily dungeon original blur mask staging");
            staging.SetActive(false);
            GameObject root = UnityEngine.Object.Instantiate(assets.BlurMaskPrefab, staging.transform, false);
            root.SetActive(false);
            root.transform.SetParent(transform.parent, false);
            UnityEngine.Object.Destroy(staging);
            mask = root.GetComponent<Zjcs.Official.WorldUI.WorldWindowBlurMask>();
            mask.BlurManager = blur;
            var popup = GetComponent<Zjcs.Official.WorldUI.WorldPopupWindow>();
            yield return mask.Prepare(popup, false);
            if (!this) yield break;
            int sortingLayer = popup.Canvas.sortingLayerID;
            int sortingOrder = popup.Canvas.sortingOrder;
            gameObject.SetActive(true);
            popup.Show();
            popup.Canvas.sortingLayerID = sortingLayer;
            popup.SetCanvasSortingOrder(sortingOrder);
            mask.Canvas.sortingLayerID = sortingLayer;
            mask.AttachToWindow(popup);
            Canvas.ForceUpdateCanvases();
            LayoutRebuilder.ForceRebuildLayoutImmediate(transform as RectTransform);
        }

        private void OnDestroy()
        {
            if (rewardRoutine != null && host) host.StopCoroutine(rewardRoutine);
            if (mask)
            {
                mask.UnattachToWindow();
                UnityEngine.Object.Destroy(mask.gameObject);
            }
            if (blur) UnityEngine.Object.Destroy(blur);
        }

        public void ShowClaimedRewards(IReadOnlyList<DailyDungeonClaimRewardDisplayItem> rewards)
        {
            DrawRewards((rewards ?? Array.Empty<DailyDungeonClaimRewardDisplayItem>())
                .Where(value => value != null && !value.IsGradeReward && value.ItemId > 0 && value.Count > 0)
                .Select(value => new RewardDisplayRow { ItemId = value.ItemId, Count = value.Count }));
            playerRow.OpenRewards((rewards ?? Array.Empty<DailyDungeonClaimRewardDisplayItem>())
                .Where(value => value != null && value.IsGradeReward && value.ItemId > 0 && value.Count > 0).ToArray());
        }

        private void BindOfficialView()
        {
            mDifficultyText.SetKey("{0}", uiBindings.DifficultyTitle(model.Run.dungeonId, model.Run.difficulty));

            Transform gradeNode = mGradeImage.transform;
            Image gradeImage = mGradeImage;
            if (gradeImage != null)
            {
                gradeImage.sprite = LoadGradeSprite(model.Run.grade);
                gradeImage.enabled = gradeImage.sprite != null;
                Image additiveGrade = gradeNode.Find("GradeImgAdd")?.GetComponent<Image>();
                if (additiveGrade != null) additiveGrade.sprite = gradeImage.sprite;
            }

            Transform playerSlot = PlayerSlot;
            GameObject playerPrefab = PlayerPrefab;
            if (playerSlot != null && playerPrefab != null)
            {
                ClearChildren(playerSlot);
                GameObject player = UnityEngine.Object.Instantiate(playerPrefab, playerSlot, false);
                uiBindings.Apply(player, "DailyDungeonEndPanelItem");
                uiBindings.BindNativeSounds(player);
                bindPlayerUi(player);
                player.name = "DailyDungeonLocalPlayer";
                DailyDungeonResultPlayerRowAdapter playerAdapter =
                    player.GetComponent<DailyDungeonResultPlayerRowAdapter>();
                if (playerAdapter == null)
                    throw new InvalidOperationException("Official daily dungeon local player row adapter is missing.");
                playerAdapter.Configure(host);
                playerAdapter.ConfigureSettlement(model.Run.grade, uiBindings, host);
                playerRow = playerAdapter;
            }

            ConfigureRewardScroll();

            SetPrefabActive(gameObject, "Content/BtnGroup/BtnBattleData", false);
            SetPrefabActive(gameObject, "Content/BtnGroup/ShareBtn", false);
            SetPrefabActive(gameObject, "Content/BtnGroup/SaveRecordBtn", false);
            SetPrefabActive(gameObject, "Content/BtnGroup/ThumbUpReportSwitchBtn", false);
        }

        private void ConfigureRewardScroll()
        {
            var binding = uiBindings.LoadBinding("GameEndPanelDailyDungeon");
            var fields = binding.awardScroll
                ?? throw new InvalidOperationException("Original award scroll fields are missing.");
            awardTiming = binding.awardContent
                ?? throw new InvalidOperationException("Original award show timing is missing.");
            rewardScroll = mAwardContent.GetComponentInChildren<Zjcs.Official.BattleResultUI.AwardLoopScrollRect>(true);
            if (!rewardScroll || !rewardScroll.content
                || DailyDungeonUiBindingModule.FindNode(transform, fields.path, null) != rewardScroll.transform)
                throw new InvalidOperationException("Current native reward-scroll fields are unbound.");
            rewardGrid = rewardScroll.content;
            rewardScroll.DefaultPrefabSource = new LoopScrollSinglePrefabSource { Prefab = Resources.Load<GameObject>(
                "Dungeons/UI/AwardPanelItem") };
            rewardScroll.dataSource = this;
        }

        private void ShowPreviewRewards()
        {
            IReadOnlyList<DailyDungeonClaimRewardDisplayItem> rewards = host.PreviewDailyDungeonRewards(
                model.ClaimId, model.AwardTimes, out _);
            IEnumerable<RewardDisplayRow> rows = (rewards ?? Array.Empty<DailyDungeonClaimRewardDisplayItem>())
                .Where(reward => reward != null && !reward.IsGradeReward && reward.ItemId > 0 && reward.Count > 0)
                .Select(reward => new RewardDisplayRow { ItemId = reward.ItemId, Count = reward.Count });
            DrawRewards(rows);
        }

        private void DrawRewards(IEnumerable<RewardDisplayRow> rows)
        {
            if (rewardGrid == null) return;
            if (rewardRoutine != null) host.StopCoroutine(rewardRoutine);
            rewardScroll.ClearCells();
            rewardRows.Clear(); waitingRewards.Clear();
            rewardRows.AddRange(rows ?? Array.Empty<RewardDisplayRow>());
            rewardRoutine = host.StartCoroutine(ShowRewardRows());
        }

        private IEnumerator ShowRewardRows()
        {
            while (this && !gameObject.activeInHierarchy) yield return null;
            if (!this) yield break;
            if (awardTiming.showDelay > 0) yield return new WaitForSeconds(awardTiming.showDelay);
            Canvas.ForceUpdateCanvases();
            LayoutRebuilder.ForceRebuildLayoutImmediate(transform as RectTransform);
            rewardScroll.totalCount = rewardRows.Count;
            rewardScroll.RefillCells();
            yield return null;
            while (waitingRewards.Count > 0)
            {
                yield return new WaitForSeconds(awardTiming.interval);
                GameObject item = waitingRewards.Dequeue();
                if (!item) continue;
                item.GetComponent<Zjcs.Official.BattleResultUI.AwardPanelItem>().Show();
            }
            rewardRoutine = null;
        }

        public void ProvideData(Transform itemTransform, int index)
        {
            RewardDisplayRow row = rewardRows[index];
            GameObject slot = itemTransform.gameObject;
            uiBindings.Apply(slot, "AwardPanelItem");
            slot.name = "AwardPanelItem_" + row.ItemId;
            Transform delay = FindPath(slot.transform, "DelayShow");
            ClearChildren(delay);
            var rowView = slot.GetComponent<Zjcs.Official.BattleResultUI.AwardPanelItem>();
            if (!rowView) throw new InvalidOperationException("The current native award-row view is missing.");
            rowView.Hide();
            GameObject awardIconPrefab = Resources.Load<GameObject>(
                "Dungeons/UI/ItemAwardIcon");
            GameObject itemIconPrefab = Resources.Load<GameObject>(
                DailyDungeonResultItemIconAdapter.ResourcePath);
            if (awardIconPrefab == null || itemIconPrefab == null)
                throw new InvalidOperationException("Original daily dungeon reward item prefabs are missing.");
            GameObject awardIcon = UnityEngine.Object.Instantiate(awardIconPrefab, delay, false);
            uiBindings.Apply(awardIcon, "ItemAwardIcon");
            uiBindings.BindNativeSounds(awardIcon);
            Transform anchor = awardIcon.GetComponent<Zjcs.Official.HomeAwardUI.HomeAwardIcon>()?.Anchor;
            if (anchor == null) throw new InvalidOperationException("Original item award anchor is missing.");
            anchor.gameObject.SetActive(true);
            GameObject icon = UnityEngine.Object.Instantiate(itemIconPrefab, anchor, false);
            uiBindings.Apply(icon, "ItemIcon");
            uiBindings.BindNativeSounds(icon);
            SetItemIcon(icon.transform, row.ItemId, row.Count);
            if (awardTiming.interval <= 0) rowView.Show();
            if (awardTiming.interval > 0) waitingRewards.Enqueue(slot);
        }

        private void SetItemIcon(Transform root, int itemId, long count)
        {
            DailyDungeonResultItemIconAdapter icon = root.GetComponent<DailyDungeonResultItemIconAdapter>();
            if (icon == null)
                icon = root.gameObject.AddComponent<DailyDungeonResultItemIconAdapter>();
            icon.Configure(host, itemId, count);
        }

        private void BindButtons()
        {
            LeaveEndUIBtn.onClick.AddListener(() => close?.Invoke());
        }

        private static Sprite LoadGradeSprite(int gradeType)
        {
            return Zjcs.Official.DungeonImages.OfficialDungeonResultGradeCatalog.Find(gradeType);
        }

        private static void SetPrefabActive(GameObject root, string path, bool active)
        {
            Transform node = FindPath(root.transform, path);
            if (node != null) node.gameObject.SetActive(active);
        }

        private static Transform FindPath(Transform root, string path)
        {
            if (root == null || string.IsNullOrEmpty(path)) return null;
            Transform direct = root.Find(path);
            if (direct != null) return direct;
            string[] parts = path.Split('/');
            Transform current = root;
            foreach (string part in parts)
            {
                Transform next = null;
                foreach (Transform child in current)
                    if (string.Equals(child.name, part, StringComparison.Ordinal))
                    {
                        next = child;
                        break;
                    }
                if (next == null) return null;
                current = next;
            }
            return current;
        }

        private static void ClearChildren(Transform root)
        {
            for (int index = root.childCount - 1; index >= 0; index--)
            {
                GameObject child = root.GetChild(index).gameObject;
                child.SetActive(false);
                UnityEngine.Object.Destroy(child);
            }
        }
    }
}
