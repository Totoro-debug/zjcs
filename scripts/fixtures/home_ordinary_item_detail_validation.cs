using System;
using System.Collections;
using System.IO;
using System.Linq;
using System.Reflection;
using Newtonsoft.Json.Linq;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.HomeCurrencyUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Offline.TreasureUI;
using Zjcs.Official.ItemDetailUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TreasurePanelUI;
using Zjcs.Official.WorldUI;

public static partial class TreasureDetailNativeValidation
{
    static void ClickOrdinaryMask(WorldPopupWindow popup)
    {
        var mask = UnityEngine.Object.FindObjectsOfType<WorldWindowMask>().Single(row => row.AttachWindow == popup);
        var pointer = new UnityEngine.EventSystems.PointerEventData(UnityEngine.EventSystems.EventSystem.current) {
            position = new Vector2(Screen.width * .5f, Screen.height * .93f),
            button = UnityEngine.EventSystems.PointerEventData.InputButton.Left
        };
        var hits = new System.Collections.Generic.List<UnityEngine.EventSystems.RaycastResult>();
        UnityEngine.EventSystems.EventSystem.current.RaycastAll(pointer, hits);
        Require(hits.Count > 0 && UnityEngine.EventSystems.ExecuteEvents
            .GetEventHandler<UnityEngine.EventSystems.IPointerClickHandler>(hits[0].gameObject) == mask.Button.gameObject,
            "The actual outside pointer hits the original blur-mask button.");
        UnityEngine.EventSystems.ExecuteEvents.ExecuteHierarchy(hits[0].gameObject, pointer, UnityEngine.EventSystems.ExecuteEvents.pointerDownHandler);
        UnityEngine.EventSystems.ExecuteEvents.ExecuteHierarchy(hits[0].gameObject, pointer, UnityEngine.EventSystems.ExecuteEvents.pointerUpHandler);
        UnityEngine.EventSystems.ExecuteEvents.ExecuteHierarchy(hits[0].gameObject, pointer, UnityEngine.EventSystems.ExecuteEvents.pointerClickHandler);
    }
    static void CheckOrdinaryBlur(WorldPopupWindow popup)
    {
        var mask = UnityEngine.Object.FindObjectsOfType<WorldWindowBlurMask>().Single(row => row.AttachWindow == popup);
        var target = (RenderTexture)mask.Image.texture;
        var previous = RenderTexture.active;
        var pixels = new Texture2D(target.width, target.height, TextureFormat.RGBA32, false);
        try {
            RenderTexture.active = target;
            pixels.ReadPixels(new Rect(0, 0, target.width, target.height), 0, 0); pixels.Apply();
            Require(pixels.GetPixels32().Select(pixel => ((int)pixel.r << 16) | ((int)pixel.g << 8) | pixel.b).Distinct().Count() > 32,
                "The ordinary blur contains the actual rendered parent, rather than an uninitialized solid mask.");
        } finally { RenderTexture.active = previous; UnityEngine.Object.Destroy(pixels); }
    }
    static IEnumerator CheckOrdinaryItemDetails(ProfileSlotCatalog profiles, string slot)
    {
        home.Hud.ShowTreasure(); yield return new WaitForSeconds(1.5f);
        var collection = home.GetComponent<OfflineTreasureWindowView>();
        Require(collection && collection.Window.State == WorldPopupWindow.EState.Show,
            "Ordinary item details use the actual scene workbench owner.");
        var owner = Field<object>(home.Hud, "nativeTreasure");
        var bindings = Field<object>(owner, "itemDetails");
        var itemWindows = Field<object>(owner, "itemWindows");
        var items = (IProfessionItemIconContext)bindings.GetType().GetProperty("Items").GetValue(bindings);
        var canOpen = bindings.GetType().GetMethod("CanOpen", BindingFlags.Instance | BindingFlags.NonPublic);
        var data = JObject.Parse(Resources.Load<TextAsset>("Treasure/workbench-item-details").text);
        var ids = data["VerifiedSourceFreeItems"].Values<int>().ToArray();
        var withSources = data["VerifiedSources"].Where(row => row["Rows"].Any()).ToArray();
        Require(ids.Length == 10 && withSources.Length == 8, "Use the verified full workbench item partition.");
        foreach (var row in withSources) {
            int id = (int)row["ItemId"];
            Require(!(bool)canOpen.Invoke(bindings, new object[] { id }),
                "An unbound source never disappears to make an ordinary popup available: " + id);
            var rows = (System.Collections.ICollection)bindings.GetType().GetMethod("SourceRows", BindingFlags.Instance | BindingFlags.NonPublic)
                .Invoke(bindings, new object[] { id });
            Require(rows.Count == row["Rows"].Count(), "Keep every configured source while its route is pending: " + id);
        }
        yield return CheckWorkbenchMapHints(owner, collection.Panel.transform, profiles, slot);
        Require(home.Profile.ApplyInventoryTransaction("ordinary-details:counts", next => {
            foreach (int id in ids) {
                var stack = next.Player.Inventory.FirstOrDefault(row => row.ItemId == id);
                if (stack == null) next.Player.Inventory.Add(new OfflineItemStack { ItemId = id, Count = 137 });
                else stack.Count = 137;
            }
        }).IsApplied, "Seed counts only in the isolated actual profile.");
        var saveFile = Path.Combine(profiles.GetSlotDirectory(slot), "city-save.json");
        var before = File.ReadAllBytes(saveFile);
        var windows = Field<OfflineHomeCurrencyWindows>(home.Hud, "nativeCurrencyWindows");
        // Exercise the thin income adapter against the same verified catalog and
        // actual scene ports after extracting its shared binding implementation.
        var incomeType = home.GetType().Assembly.GetType("Zjcs.Presentation.Home.OfflineHomeIncomeItemDetails", true);
        Func<GameObject, Transform, GameObject> instantiate = (prefab, parent) => (GameObject)itemWindows.GetType()
            .GetMethod("Instantiate", BindingFlags.Instance | BindingFlags.NonPublic).Invoke(itemWindows, new object[] { prefab, parent });
        var income = (IItemDetailBindings)Activator.CreateInstance(incomeType, BindingFlags.Instance | BindingFlags.NonPublic,
            null, new object[] { items, Field<IProfessionImageResourceLoader>(owner, "images"), instantiate,
                (Action<GameObject>)windows.Close, (Func<string, string>)(key => key), null }, null);
        var incomeData = JObject.Parse(Resources.Load<TextAsset>("Home/income-item-details").text);
        foreach (var row in incomeData["Items"]) {
            int id = (int)row["ClassId"];
            var definition = income.Detail(id);
            Require(definition.Info.ClassId == id && (int)definition.Info.Quality == (int)row["Quality"]
                && definition.NameKey == (string)row["NameKey"], "The income adapter retains its original item definition: " + id);
            bool empty = incomeData["VerifiedSourceFreeItems"].Values<int>().Contains(id);
            Require((bool)canOpen.Invoke(income, new object[] { id }) == empty,
                "The shared income adapter keeps unbound original sources gated: " + id);
            if (empty) Require(income.Sources(id).Count == 0, "Proven source-free income keeps an empty original source list: " + id);
        }
        bool lifetimeOnly = Environment.GetEnvironmentVariable("ZJCS_ORDINARY_LIFETIME_FOCUSED") == "1";
        if (!lifetimeOnly) foreach (int id in ids) {
            Debug.Log("ORDINARY_ITEM_DETAIL_CHECK: " + id);
            GameObject root = null;
            items.PopupInfoDialog(items.GetItemInfo(id), collection.Panel, 173, ready => root = ready);
            yield return new WaitForSeconds(.9f);
            Require(root, "The scene's real item callback opens native ordinary details: " + id);
            var dialog = root.GetComponent<ItemDetailDialog>();
            var popup = root.GetComponent<WorldPopupWindow>();
            Require(dialog && popup.State == WorldPopupWindow.EState.Show && popup.MaskType == 3 && popup.WindowType == 2,
                "Keep the original ordinary dialog and blur mask: " + id);
            Require(popup.Canvas.sortingOrder > collection.Window.Canvas.sortingOrder,
                "Ordinary details sort above their actual owning collection: " + id);
            CheckOrdinaryBlur(popup);
            Require(dialog.ItemInfo.ClassId == id && dialog.RequireCount == 173 && dialog.ItemImage.sprite && dialog.QualityBg.sprite,
                "Bind the real item, requested count and original sprites: " + id);
            Require(!string.IsNullOrEmpty(dialog.NameText.Text) && !dialog.NameText.Text.Contains("item_")
                && dialog.ItemCountGo.activeSelf && dialog.ItemCountText.Text.Contains("137"),
                "Original language and actual inventory count are visible: " + id);
            Require(!dialog.ItemSourceObj.activeSelf, "Only proven source-free items omit the source list: " + id);
            if (id == 1102 || id == 734) yield return Capture("26-ordinary-item-" + id);
            ClickOrdinaryMask(popup); yield return new WaitForSeconds(.8f);
            Require(!root, "Pointer close drains the original ordinary dialog and its blur mask: " + id);
        }
        Require(before.SequenceEqual(File.ReadAllBytes(saveFile)), "Browsing all source-free workbench items never rewrites the role save.");

        // One complete real pointer path from the collection's original gift row.
        var tabs = Field<MonoDictionary<TreasureTabType, WorldTabItem>>(collection.Panel, "mTabDict");
        ClickFamilyTab(tabs[TreasureTabType.Achievement]); yield return new WaitForSeconds(.9f);
        var giftTabs = collection.Content.GetComponentInChildren<AchievementPanelWithTypes>(true).ToggleGroup;
        ClickFamilyTab(giftTabs.GetAllTabs().Single(tab => tab.GetComponent<AchievementToggleType>().ParamItem.AchievementType == 15));
        yield return new WaitForSeconds(.8f);
        yield return Capture("27-workbench-star-gifts");
        var gift = collection.Content.GetComponentsInChildren<ItemIcon>(true)
            .First(icon => icon.gameObject.activeInHierarchy && ids.Contains(icon.myInfo?.ClassId ?? 0));
        int giftId = gift.myInfo.ClassId;
        Click(gift.GetComponent<Button>()); yield return new WaitForSeconds(.9f);
        var giftDetail = UnityEngine.Object.FindObjectsOfType<ItemDetailDialog>().Single(dialog => dialog.ItemInfo?.ClassId == giftId);
        Require(giftDetail.GetComponent<WorldPopupWindow>().State == WorldPopupWindow.EState.Show,
            "A real pointer on the original gift reward opens the native ordinary dialog.");
        Require(home.Profile.ApplyInventoryTransaction("ordinary-details:count-update", next =>
            next.Player.Inventory.Single(row => row.ItemId == giftId).Count = 219).IsApplied,
            "The actual role commits a later inventory update.");
        yield return new WaitForSeconds(.8f);
        Require(giftDetail.ItemCountText.Text.Contains("219"), "An already-open original detail receives the actual profile count event.");
        yield return Capture("27-ordinary-gift-count-update");
        collection.Close(); yield return new WaitForSeconds(.8f);
        Require(giftDetail && giftDetail.ItemImage.sprite, "The ordinary child retains its resources after the collection closes.");
        windows.Close(giftDetail.gameObject); yield return new WaitForSeconds(.8f);
        Require((int)itemWindows.GetType().GetProperty("Count", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(itemWindows) == 0,
            "The shared ordinary family releases after the real hide animation.");
        Require(windows.WindowCount == 0, "Ordinary detail closure leaves no mask or native window behind.");
        var cold = OfflineMainlineProgressSession.OpenCharacter(profiles, slot);
        Require(cold.InventoryCount(giftId) == 219, "The actual inventory update survives a cold save reload.");
        home.Hud.ShowTreasure(); yield return new WaitForSeconds(1.1f);
        items.PopupInfoDialog(items.GetItemInfo(ids[0]), collection.Panel, 0, _ => { });
        home.Close(); home = null; yield return new WaitForSeconds(1.2f);
        Require(!collection, "Closing the scene during ordinary popup preparation drains the entire scene owner.");
    }
}
