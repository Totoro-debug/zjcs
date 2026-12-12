using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.HomeCurrencyUI;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.ItemMergeUI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.ItemMergeUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Presentation.Home;
using NativeAward = Zjcs.Official.HomeCartWindowsUI.AwardPanel;
using AwardData = Zjcs.Official.HomeAwardUI.AwardData;

public static partial class TreasureDetailNativeValidation
{
    static IEnumerator CheckItemMerge(ProfileSlotCatalog profiles, string slot, string saveRoot)
    {
        var assets = OfflineItemMergeAssets.LoadDefault();
        var catalog = OfflineItemMergeCatalog.LoadDefault();
        const int product = 41401;
        var fees = catalog.CreateRules().GetMaterials(product, 4);
        Require(home.Profile.ApplyInventoryTransaction("native-merge:fund", next => {
            next.Player.Level = 30;
            next.Player.SubRank = 3;
            next.Player.Inventory.RemoveAll(item => item.ItemId == product || fees.ContainsKey(item.ItemId));
            foreach (var fee in fees)
                if (!OfflineInventoryOperations.Grant(next.Player, fee.Key, fee.Value, DateTimeOffset.UtcNow.ToUnixTimeSeconds()).IsApplied)
                    throw new InvalidOperationException("Cannot fund the actual native merge recipe.");
        }).IsApplied, "Fund four original workbench-material recipes at their actual level-thirty qualification.");

        for (int pass = 0; pass < 2; pass++) {
            using var scene = new MergePageFixture(assets);
            string before = JsonUtility.ToJson(home.Profile.Save);
            var blocked = JsonUtility.FromJson<OfflineMainlineSave>(before); blocked.Player.Level = 1;
            Require(scene.Limits.IsTransactionLimited(blocked, 8001), "The exact candidate snapshot enforces the original global level gate.");
            blocked.Player.Level = 11; blocked.Player.SubRank = 1;
            Require(scene.Limits.IsTransactionLimited(blocked, 8001), "The original subrank base-level cap still blocks an unpromoted level-eleven snapshot.");
            Require(!scene.Limits.IsTransactionLimited(home.Profile.Save, product), "The actual role unlocks the original workbench-material recipe through its real composite condition.");
            Require(before == JsonUtility.ToJson(home.Profile.Save), "Qualification queries never modify the actual role.");
            Require(scene.Services.GetLimit(8001) == null, "Missing per-product limit stays absent instead of inheriting the global tuple.");
            var locked = scene.Services.GetLimit(1531);
            Require(locked != null && !locked.IsMet(scene.Services)
                && locked.GetLimitText().Key == "function_limit_level" && Convert.ToInt32(locked.GetLimitText().Args[0]) == 41,
                "A separate level-forty-one product keeps its actual native lock and original text arguments.");

            yield return new WaitForSeconds(.5f);
            yield return Capture("29-merge-empty-" + pass);
            Click(scene.View.Panel.EmptyBtn);
            yield return new WaitForSeconds(1.2f);
            var dialog = UnityEngine.Object.FindObjectsOfType<ComposeTargetDialog>().Single();
            Require(dialog.GetComponent<WorldPopupWindow>().State == WorldPopupWindow.EState.Show,
                "The original empty-page button opens the actual native target dialog and its show animation.");
            object[] lookup = { product, 0 };
            bool found = (bool)typeof(ComposeTargetDialog).GetMethod("TrySelectTargetItem", System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic).Invoke(dialog, lookup);
            Require(found, "The original list query locates the actual product row without selecting it.");
            Field<LoopVerticalScrollRectMulti>(dialog, "mScroll").RefillCells((int)lookup[1]);
            yield return null;
            var row = dialog.GetComponentsInChildren<ComposeTargetPanelListItem>().Single(item => item.ItemInfo?.ClassId == product);
            yield return Capture("30-merge-targets-" + pass);
            Click(Field<Button>(row, "mButton"));
            yield return new WaitForSeconds(.8f);
            Require(!scene.View.Panel.EmptyPanel.activeSelf
                && scene.View.Panel.MergeDetailPanel.ProductItem.myInfo.ClassId == product,
                "A native pointer selection closes its dialog and opens the original detail page.");
            Require(!UnityEngine.Object.FindObjectsOfType<ComposeTargetDialog>().Any(), "Target dialog finishes its hide animation and releases its native scope.");

            var detail = scene.View.Panel.MergeDetailPanel;
            if (pass == 0) {
                Click(detail.SetCountSlider.MaxBtn); yield return null;
                Require(detail.SetCountSlider.CurrentCount == 4, "The native maximum button uses actual direct material capacity.");
                Click(detail.SetCountSlider.MinusBtn); yield return null;
                Require(detail.SetCountSlider.CurrentCount == 3, "The native minus button refreshes the requested quantity and exact costs.");
                var expectedFees = catalog.CreateRules().GetMaterials(product, 3);
                foreach (var fee in expectedFees)
                    Require(detail.UseItemContent.ItemIconList.Any(icon => icon.myInfo.ClassId == fee.Key && icon.RequireCountBlackBoard == fee.Value),
                        "Original material controls display the exact selected cost: " + fee.Key);
                yield return Capture("31-merge-detail");
                Click(detail.UseItemContent.UseItemBtn);
                yield return new WaitForSeconds(1.2f);
                Require(home.Profile.InventoryCount(product) == 3, "The actual native merge button grants exactly three products.");
                foreach (var fee in expectedFees)
                    Require(home.Profile.InventoryCount(fee.Key) == fees[fee.Key] - fee.Value, "The same saved transaction debits the actual selected fee.");
                float awardDeadline = Time.realtimeSinceStartup + 30;
                while (scene.AwardRoot && scene.AwardRoot.GetComponent<WorldPopupWindow>().State != WorldPopupWindow.EState.Show
                    && Time.realtimeSinceStartup < awardDeadline) yield return null;
                yield return Capture("32-merge-award");
                Require(scene.AwardsShown == 1 && scene.AwardRoot
                    && scene.AwardRoot.GetComponent<WorldPopupWindow>().State == WorldPopupWindow.EState.Show,
                    "The source-specific reward handler opens the shared original AwardPanel once: shown=" + scene.AwardsShown
                    + ", state=" + (scene.AwardRoot ? scene.AwardRoot.GetComponent<WorldPopupWindow>().State.ToString() : "missing"));
                Require(scene.AwardRoot.GetComponentsInChildren<TMPro.TMP_Text>(true).Any(text => text.text == scene.View.Localize("MergePanel.AwardTitle")),
                    "The actual native award panel retains the original merge title.");
                while (!Field<bool>(scene.AwardRoot.GetComponent<NativeAward>(), "mCanClose")
                    && Time.realtimeSinceStartup < awardDeadline) yield return null;
                Require(Field<bool>(scene.AwardRoot.GetComponent<NativeAward>(), "mCanClose"), "The original award close delay completes before pointer input.");
                Click(Field<Button>(scene.AwardRoot.GetComponent<NativeAward>(), "mCloseBtn"), new Vector2(.5f, .1f));
                yield return new WaitForSeconds(.8f);
                Require(!scene.AwardRoot || !scene.AwardRoot.activeInHierarchy, "The actual award close button finishes its native hide animation.");
                Require(detail.SetCountSlider.CurrentCount == 1, "The original detail refresh clamps quantity to the one remaining direct recipe.");
            }
            else {
                Require(home.Profile.InventoryCount(product) == 3 && detail.SetCountSlider.CurrentCount == 1,
                    "The actual cold scene restores saved products and recomputes remaining native capacity.");
                Require(scene.AwardsShown == 0, "Cold scene construction never replays the already presented committed reward.");
                yield return Capture("33-merge-cold-detail");
            }
            var cold = OfflineMainlineProgressSession.OpenCharacter(profiles, slot);
            Require(cold.InventoryCount(product) == 3, "A separate disk reader confirms the durable actual product balance.");
            Require(errors == 0, "Native merge target, quantity, costs, award and scope cleanup produce no Unity errors.");
            scene.Close(); yield return new WaitForSeconds(.4f);
            Require(scene.ViewReleased, "Native page resources release after all owned windows finish closing.");
            scene.Dispose();
            home.Close(); home = null; yield return null;
            Require(errors == 0, "Native page, award and actual home cleanup complete without Unity errors.");
            if (pass == 0) {
                home = HomeFeatureRuntime.BeginWithNativePointer(slot, saveRoot, null, new Pointer());
                home.TutorialAutoStartEnabled = false;
                for (int i = 0; i < 12; i++) yield return null;
            }
        }
    }

    sealed class MergePageFixture : IDisposable
    {
        [Serializable] sealed class SourceDocument { public string manifest; public SourceRecord[] VerifiedSources; }
        [Serializable] sealed class SourceRecord { public int ItemId; public SourceRow[] Rows; }
        [Serializable] sealed class SourceRow : IProfessionItemSource {
            public int Type, BlockCondition;
            public ItemSourceType SourceType => (ItemSourceType)Type;
            public int ItemId { get; set; }
        }
        public readonly OfflineItemMergePageView View = new OfflineItemMergePageView();
        public readonly OfflineItemMergeViewLimits Limits;
        public OfflineItemMergeViewServices Services;
        public int AwardsShown;
        public GameObject AwardRoot;
        public bool ViewReleased;
        readonly GameObject root;
        readonly OfflineProfessionImageResourceLoader images;
        readonly OfflineProfessionSoundHost sound;
        readonly OfflineHomeBedAwards items;
        readonly OfflineHomeAwardPanel awards;
        readonly HomeFeatureRuntime owner;
        bool closed, disposed;
        public MergePageFixture(OfflineItemMergeAssets assets)
        {
            owner = home;
            var windows = Field<OfflineHomeCurrencyWindows>(owner.Hud, "nativeCurrencyWindows");
            var common = Field<OfflineHomeCurrencyWindowBindings>(windows, "bindings");
            var localize = Field<OfflinePartnerLocalizationService>(owner, "<HomeLocalization>k__BackingField");
            localize.AddTexts(assets.Texts);
            var conditions = owner.CreateItemMergeConditions(assets, text => throw new InvalidOperationException("Unexpected original limit diagnostic: " + text));
            Limits = conditions.Limits;
            images = new OfflineProfessionImageResourceLoader(assets.Images);
            sound = owner.gameObject.AddComponent<OfflineProfessionSoundHost>();
            sound.Bind(OfflineHomeTreasureAssets.LoadDefault().Audio, installAsGlobal: false);
            var sourceData = JsonUtility.FromJson<SourceDocument>(Resources.Load<TextAsset>("Treasure/workbench-item-details").text);
            if (string.IsNullOrEmpty(sourceData.manifest)) throw new InvalidOperationException("Use the verified actual workbench sources.");
            var sourceRows = sourceData.VerifiedSources.ToDictionary(record => record.ItemId, record => {
                foreach (var row in record.Rows) row.ItemId = record.ItemId;
                return (IReadOnlyList<IProfessionItemSource>)record.Rows;
            });
            var sourceMaps = owner.CreateWorkbenchMapSources();
            var canUse = Zjcs.Offline.HomeUI.OfficialCurrentHomeRuleAssetCatalog.LoadDefault().Rows("item")
                .ToDictionary(row => Convert.ToInt32(row["ClassId"]), row => Convert.ToBoolean(row["CanUse"]));
            items = new OfflineHomeBedAwards(owner, common.Canvas, common.PostSound, new[] { 41401 }, assets.Images);
            items.TryExtraText = key => assets.Texts.TryGetValue(key, out var text) ? text : null;
            awards = new OfflineHomeAwardPanel(windows, new OfflineHomeAwardPanelServices(() => owner.Profile != null, items,
                items.IsIgnoreShowAward, id => canUse[id],
                _ => throw new InvalidOperationException("This component fixture does not open item-use details."), windows.Close),
                key => localize.GetText(key, localize.CurrentLanguage));
            root = new GameObject("Native merge component fixture", typeof(RectTransform), typeof(Canvas), typeof(GraphicRaycaster)); root.SetActive(false);
            root.transform.SetParent(common.Canvas.transform, false);
            var rect = (RectTransform)root.transform; rect.anchorMin = Vector2.zero; rect.anchorMax = Vector2.one; rect.sizeDelta = Vector2.zero;
            var canvas = root.GetComponent<Canvas>(); canvas.overrideSorting = true; canvas.sortingOrder = common.Canvas.sortingOrder + 10;
            var page = UnityEngine.Object.Instantiate(assets.Panel, root.transform, false);
            var routing = new ProfessionAwardManager<object>(_ => throw new InvalidOperationException("Do not grant a committed local reward twice."),
                message => message is OfflineItemMergeReward reward ? (int)reward.Source : throw new InvalidOperationException("Unexpected test reward."));
            View.Released += () => ViewReleased = true;
            View.BindEmbedded(page, assets, new OfflineItemMergePageContext {
                Windows = windows, StackingOwner = canvas, Font = OfflineHomeHudAssets.LoadDefault().defaultFont,
                Images = images,
                Sound = sound, PostSound = common.PostSound, LocalizeFallback = key => localize.GetText(key, localize.CurrentLanguage),
                BindNativeTree = _ => { },
                CreateServices = view => Services = new OfflineItemMergeViewServices(owner.Profile, assets,
                    OfflineItemMergeCatalog.LoadDefault(), Limits, conditions.Player, routing,
                    (reward, title) => { AwardsShown++; AwardRoot = awards.Show(new List<AwardData> {
                        new AwardData { Catalog = items, AwardId = reward.ItemId, Amount = reward.Amount } }, view.Panel, title); },
                    response => owner.StartCoroutine(Reply(response)),
                    result => throw new InvalidOperationException("Unexpected actual merge failure: " + result.Code + ":" + result.Message),
                    view.PopupTargets, view.CloseTargets, (key, args) => owner.Hud.ShowNotice(localize.GetTextFormated(key, localize.CurrentLanguage, args)),
                    _ => throw new InvalidOperationException("This item-info-only fixture does not bind expiring item data."),
                    location => sourceMaps.CanGetItemFromMapLocation((Zjcs.Official.ItemSources.ItemSourceMapLocationData)location)),
                CreateItems = view => new OfflineSceneItemIconContext(owner.PartnerGiftBindings, assets.IconConfig, Services,
                    assets.Item, (prefab, parent, flags) => view.Instantiate(prefab, parent),
                    (item, window, count, ready) => throw new InvalidOperationException("Item details are a separate integration scope."),
                    (item, window, count, ready) => throw new InvalidOperationException("Item details are a separate integration scope.")) {
                    ItemNameKey = id => assets.Item(id).NameKey,
                    SourceData = id => sourceRows.TryGetValue(id, out var rows) && rows.Cast<SourceRow>().All(row => row.BlockCondition == 0)
                        ? rows : throw new InvalidOperationException("Bind the actual remaining item sources before querying: " + id),
                    LocationInfos = sourceMaps.GetLocationInfos,
                    MergeAvailability = (id, recursion) => Services.Rules.CanMerge(Services, id, recursion) },
                CreateCosts = view => new OfflineNativeUseItemBindings(owner.PartnerGiftBindings, Services, view.Materials,
                    item => assets.Item(item.ClassId).ItemType, assets.Data.MoneyId,
                    (_, _) => throw new InvalidOperationException("The funded recipe has no missing money."),
                    _ => throw new InvalidOperationException("Native manual merge uses its original direct red-dot query."),
                    (id, recursion) => Services.Rules.CalcCanMergeAmout(Services, id, recursion))
            });
            root.SetActive(true); canvas.overrideSorting = true; canvas.sortingOrder = common.Canvas.sortingOrder + 10;
            root.transform.SetAsLastSibling();
        }
        static IEnumerator Reply(Action response) { yield return null; response(); }
        public void Close()
        {
            if (closed) return; closed = true;
            if (root) root.SetActive(false);
            awards.Dispose(); View.Dispose();
        }
        public void Dispose()
        {
            if (disposed) return; disposed = true;
            Close(); items.Dispose();
            if (sound) UnityEngine.Object.Destroy(sound);
            if (root) UnityEngine.Object.Destroy(root);
        }
    }
}
