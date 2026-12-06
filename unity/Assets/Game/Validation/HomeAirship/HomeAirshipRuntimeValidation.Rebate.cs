using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Offline.Commerce;
using Zjcs.Offline.HomeActivityEntryUI;
using Zjcs.Offline.HomeAirshipUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.HomeActivityEntryUI;
using Zjcs.Official.HomeAirship;
using Zjcs.Official.HomeAwardUI;
using Zjcs.Official.HomeCartWindowsUI;
using Zjcs.Official.HomeFunctionMenuUI;
using Zjcs.Official.HomeFurniture;
using Zjcs.Official.HomeHudInfrastructureUI;
using Zjcs.Official.HomeUI;
using Zjcs.Official.PayRebatePageUI;
using Zjcs.Official.PayRebateUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Presentation.Commerce;
using Zjcs.Validation.HomeCommon;
using Object = UnityEngine.Object;

public static partial class HomeAirshipRuntimeValidation
{
    private static T Property<T>(object owner, string name) => (T)owner.GetType().GetProperty(name).GetValue(owner);
    private static object RebateScope => Field<object>(home.Hud, "nativeRebateActivities");
    private static OfflineHomeRebateActivityData RebateData => Property<OfflineHomeRebateActivityData>(RebateScope, "Data");
    private static CommerceFeatureRuntime RebateCommerce => Property<CommerceFeatureRuntime>(RebateScope, "Commerce");
    private static IEnumerator RebateClick(Button button)
    {
        yield return HomeValidationInput.WaitUntilClickable(button, Require);
        HomeValidationInput.ClickVisible(button, Require);
        yield return Frames(2);
    }
    private static IEnumerator RebateClose<T>() where T : MonoBehaviour
    {
        var root = Object.FindObjectOfType<T>();
        yield return RebateClick(root.GetComponentInChildren<CloseWindowBtn>(true).GetComponent<Button>());
        yield return Until(() => !root, "Original rebate child completes hide and destruction");
    }
    private static ActivityEntryBtn RebateButton => Field<GameObject>(home.Hud, "homePanel")
        .transform.Find("Content/Right/EventEntry").GetComponentInChildren<ActivityEntryBtn>(true);
    private static ActivityEntryCommonItem[] RebateRows => Object.FindObjectsOfType<ActivityEntryCommonItem>()
        .Where(value => value.gameObject.activeInHierarchy).ToArray();
    private static void CashOrder()
    {
        var commerce = RebateCommerce;
        var product = commerce.Catalog.Data.vouchers.OrderByDescending(value => commerce.Catalog.MoneyCost(value.moneyCostId).currencyCost).First();
        Require(commerce.Purchase(commerce.Quote("voucher", product.id, 0), CommercePaymentMethod.CashConfirmation).Code == CommerceTransactionCode.Applied,
            "Commit an actual simulated cash order through the durable commerce transaction");
        home.Hud.RefreshCounts();
    }
    private static IEnumerator CheckRebate()
    {
        var profile = OfflineMainlineProgressSession.OpenCharacter(new ProfileSlotCatalog(SaveRoot), "slot-1");
        var config = OfficialCharacterAssetCatalog.LoadDefault().Load();
        Require(profile.ApplyCharacterMutation(player => {
            player.SubRank = 4; player.Level = 9; player.Experience = config.CumulativeLevelExperience[9];
        }, "rebate-home-start").IsApplied, "Prepare a real character below the personal rebate gate");
        Open(); yield return Frames(8);
        var homeTextures = ProfessionAppearanceTextureBindings.Current;
        Require(RebateButton && !RebateButton.gameObject.activeSelf && RebateData.ActivityEntryDatas.Count == 0,
            "The real Home native activity button stays hidden before its personal conditions");
        var panel = Field<GameObject>(home.Hud, "homePanel");
        var menuButton = panel.transform.Find("Content/FunctionEntryGroup/FunctionEntryFunc/Content/Entry/EntryBtnFolded").GetComponent<Button>();
        yield return RebateClick(menuButton);
        var menu = Field<GameObject>(home.Hud, "functionsPanel");
        yield return Until(() => menu.activeInHierarchy, "The actual native function menu opens");
        Require(menu.GetComponentsInChildren<ActivityEntryBaseItem>(false).Length == 0,
            "The native recommendation has no locked rebate entry");
        SetLevel(10);
        Require(home.Profile.ApplyInventoryTransaction("rebate-home-map", save => {
            save.Player.UnlockedMapClassIds.Add(11);
        }).IsApplied, "Commit the original personal map unlock");
        home.Hud.RefreshCounts();
        yield return Frames(8);
        ActivityRecommendEventUpItem VisibleRecommendation() => menu.GetComponentsInChildren<ActivityRecommendEventUpItem>(false)
            .FirstOrDefault(value => value.Items && value.Items.CurItem && HomeValidationInput.IsVisibleToPointer(value.gameObject));
        yield return Until(() => VisibleRecommendation(),
            "The open native function menu receives the same live unlocked introduction record");
        var recommendation = VisibleRecommendation();
        Require(ReferenceEquals(recommendation.Items.CurItem.ActivityEntryData, RebateData.ActivityEntryDatas.Single()),
            "The menu recommendation borrows the actual shared activity record");
        yield return Capture("rebate-02-menu-recommendation");
        HomeValidationInput.ClickVisible(recommendation.gameObject,Require);
        yield return Until(() => Shown<TopUpRebatePanel>(), "Native menu recommendation opens the original rebate introduction");
        Require(Field<WorldMultiLanguageText>(Object.FindObjectOfType<TopUpRebatePanel>(),"mRuleText").Text.Contains("1元=1")
            && !Field<WorldMultiLanguageText>(Object.FindObjectOfType<TopUpRebatePanel>(),"mRuleText").Text.Contains("UI_CNY_Count"),
            "The original rule's nested currency argument resolves through the owning popup's Chinese catalog");
        yield return Capture("rebate-01-home-introduction");
        yield return RebateClose<TopUpRebatePanel>();
        if (menu.activeInHierarchy) Require(home.Hud.TryHandleBack(), "The actual Home back route dismisses its native function menu");
        yield return Until(() => !menu.activeInHierarchy, "The native menu returns to the actual Home HUD");

        yield return RebateClick(Field<Button>(RebateButton, "mEntryBtn"));
        yield return Until(() => Shown<ActivityEntryPanel>(), "The real HUD button opens the original activity overview");
        Require(RebateRows.Length == 1 && ReferenceEquals(RebateRows[0].ActivityEntryData, RebateData.ActivityEntryDatas.Single()),
            "The native overview and native menu use the same unlocked record");
        yield return RebateClick(Field<Button>(RebateRows.Single(), "mEntryBtn"));
        yield return Until(() => Shown<TopUpRebatePanel>(), "The real overview opens the same original introduction");
        var intro = Object.FindObjectOfType<TopUpRebatePanel>();
        Require(intro.GetComponent<Canvas>().sortingOrder > Object.FindObjectOfType<ActivityEntryPanel>().GetComponent<Canvas>().sortingOrder,
            "The native introduction renders above its live original overview");
        var windows = Field<Zjcs.Offline.HomeCurrencyUI.OfflineHomeCurrencyWindows>(home.Hud, "nativeCurrencyWindows");
        int windowCount = windows.WindowCount;
        yield return RebateClick(Field<Button>(intro, "mShowPayDetailBtn"));
        yield return Until(() => windows.WindowCount == windowCount + 1, "The original pay detail opens inside the real Home popup stack");
        pointer.ClickScreen(new Vector2(2, Screen.height / 2));
        yield return Until(() => windows.WindowCount == windowCount, "Injected scene pointer closes the native pay detail through its actual global subscription");
        yield return RebateClose<TopUpRebatePanel>();

        while (RebateCommerce.CurrentCashRechargeValue < 3600) CashOrder();
        yield return Until(() => RebateRows.Length == 2, "Actual new cash adds the pending take entry to the live overview");
        var tip = RebateButton.GetComponentsInChildren<TipDotNodeLinker>(true).Single();
        yield return Until(() => tip.IsShowTip, "Actual pending cash reaches the original Home activity tip graph");
        Require(tip.StateInfo.TipLevel == ETipDotLevelType.VeryUnImportant, "The Home activity button preserves the original pending tip priority");
        long cash = RebateCommerce.CurrentCashRechargeValue;
        long expected = RebateCommerce.CurrentRebateVoucher - RebateCommerce.ClaimedRebateVoucherValue;
        long beforeVoucher = home.Profile.InventoryCount(16);
        yield return RebateClick(Field<Button>(RebateRows.Single(value => value.ActivityEntryData.Type == ActivityEntryType.PayRebate), "mEntryBtn"));
        yield return Until(() => Shown<PayRebateTakePanel>() && Field<CanvasGroup>(Object.FindObjectOfType<PayRebateTakePanel>(), "mCanvasGroup").alpha == 1,
            "The native take entry opens its original animated claim page");
        yield return Frames(1);
        yield return RebateClick(Field<Button>(Object.FindObjectOfType<PayRebateTakePanel>(), "mTakeButton"));
        yield return Until(() => Shown<PayRebateConfirmTakeDialog>(), "The original claim opens its native second confirmation");
        var confirm = Object.FindObjectOfType<PayRebateConfirmTakeDialog>();
        yield return Until(() => Field<WorldStateSwitcher<bool>>(confirm, "mCanTakeStateSwitcher").State, "The actual native three-second confirmation finishes");
        yield return Frames(1);
        yield return RebateClick(Field<Button>(confirm, "mConfirmBtn"));
        yield return Until(() => Shown<AwardPanel>() && Field<AwardContent>(Object.FindObjectOfType<AwardPanel>(), "mAwardContent").ShowItemState == AwardContent.ShowItemStateType.ShowFinished,
            "The actual committed claim plays the complete native award presentation");
        yield return Until(() => RebateData.ActivityEntryDatas.Count == 1 && !tip.IsShowTip, "The committed claim removes its pending entry and clears the Home graph");
        Require(home.Profile.InventoryCount(16) == beforeVoucher + expected && home.Profile.InventoryCount(36000) == 1 && home.Profile.InventoryCount(36100) == 1,
            "The actual saved claim grants its exact voucher delta and both costumes once");
        yield return Capture("rebate-03-native-award");
        yield return new WaitForSeconds(4);
        var award = Object.FindObjectOfType<AwardPanel>();
        var close = Field<Button>(award, "mCloseBtn");
        var data = new PointerEventData(EventSystem.current) { position = new Vector2(16,16), button = PointerEventData.InputButton.Left };
        var hits = new List<RaycastResult>(); EventSystem.current.RaycastAll(data,hits);
        Require(hits.Count > 0 && ExecuteEvents.GetEventHandler<IPointerClickHandler>(hits[0].gameObject) == close.gameObject,
            "An empty native award area raycasts to its original close button");
        ExecuteEvents.ExecuteHierarchy(hits[0].gameObject,data,ExecuteEvents.pointerClickHandler);
        yield return Until(() => !award && !Object.FindObjectOfType<PayRebateTakePanel>(), "Closing the native award returns through its take owner");
        yield return RebateClose<ActivityEntryPanel>();

        Require(home.Profile.SetStoryProgress("NationShop_1",1,2,"rebate-airship-story").IsApplied, "Commit the original Airship story prerequisite");
        SetLevel(40);
        yield return Until(() => home.HasFurnitureForSkin(13), "The real Airship automatically repairs at its original level");
        yield return Until(() => Shown<FurnitureRepairedNotifyDialog>(), "Automatic repair opens the actual native unlock notification");
        for (int retry = 0; retry < 14 && home.Hud.AnyModalOpen; retry++) {
            var notification = Object.FindObjectOfType<FurnitureRepairedNotifyDialog>();
            if (notification) {
                yield return Until(() => Shown<FurnitureRepairedNotifyDialog>(), "The original building unlock animation finishes");
                CloseWindow<FurnitureRepairedNotifyDialog>(); yield return Frames(8);
            } else yield return Frames(8);
        }
        yield return Until(() => !home.Hud.AnyModalOpen, "All real unlock presentations return to Home");
        Focus();
        var banner = home.NativeFurnitureInstance(EFurniture.Airship).GetComponentsInChildren<AirShipBanner>(true).First(value => value.gameObject.activeInHierarchy);
        var entries = banner.BannerServices.ActivityEntries().ToArray();
        Require(entries.Any(value => value.EntryType == 7 && value.ActivityId == 0) && entries.Any(value => value.EntryType == 18 && value.ActivityId == 100)
            && entries.All(value => value.EntryType != 17), "Native Airship rotation combines the original introduction banner and season preview, with no invented take banner");
        yield return Until(() => {
            var root = Field<GameObject>(banner,"mBanner");
            var item = root ? root.GetComponentInChildren<AirshipActivityBannerItem>() : null;
            return item && Field<WorldMultiLanguageText>(item,"mTitleTxt").myKey == "activity_entry_TopUpRebate_0_mainTitle";
        }, "Original elapsed-time Airship rotation mounts the native recharge rebate banner");
        yield return Capture("rebate-04-airship-banner");
        var collider = Field<List<GameObject>>(banner,"mTouchList").Select(value => value.GetComponent<Collider>())
            .First(value => value && value.enabled && value.gameObject.activeInHierarchy);
        pointer.Click(collider.bounds.center);
        yield return Until(() => Shown<TopUpRebatePanel>(), "Injected world input on the native Airship banner opens the original rebate page");
        var scope = RebateScope;
        home.Close(); home = null;
        yield return Until(() => Property<bool>(scope,"Released"), "Leaving Home with the native introduction open releases its complete appearance, popup and input owners");
        Require(!ReferenceEquals(ProfessionAppearanceTextureBindings.Current, homeTextures),
            "The exited Home restores its parent texture binding before a new Home can acquire it");
        Open(); yield return Frames(8);
        Require(RebateCommerce.CurrentCashRechargeValue == cash && RebateCommerce.ClaimedRebateVoucherValue == expected
            && RebateData.ActivityEntryDatas.Count == 1 && home.Profile.InventoryCount(36000) == 1 && home.Profile.InventoryCount(36100) == 1,
            "Cold reload preserves actual cash, cumulative claim and one copy of each costume, while retaining only the permanent introduction");
        CashOrder();
        yield return Until(() => RebateData.ActivityEntryDatas.Count == 2, "A later actual cash order restores only its unclaimed difference after cold reload");
        Require(home.Profile.InventoryCount(36000) == 1 && home.Profile.InventoryCount(36100) == 1, "New cash never duplicates the already claimed costumes");
        scope = RebateScope; home.Close(); home = null;
        yield return Until(() => Property<bool>(scope,"Released"), "The restored actual Home releases the shared activity owner cleanly");
        Require(errors == 0, "The complete real Home rebate route produces no Unity errors");
    }
}
