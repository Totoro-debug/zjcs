using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using Newtonsoft.Json.Linq;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.Commerce;
using Zjcs.Offline.HomeUI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.AppearanceDetailUI;
using Zjcs.Official.AppearancePreviewUI;
using Zjcs.Official.HomeCartWindowsUI;
using Zjcs.Official.ItemAppearanceUI;
using Zjcs.Official.ItemDetailUI;
using Zjcs.Official.PayInfoTableUI;
using Zjcs.Official.PayRebatePageUI;
using Zjcs.Official.PayRebateUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Presentation.Commerce;

public static partial class HomeCurrencyWindowsNativeValidation
{
    internal static int TakeFlowChecks;
    internal static bool TakeFlowFinished;
    static partial void AdditionalResult(ref string message)
    {
        File.WriteAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "rebate-takeflow-result.json"),
            new JObject { { "passed", TakeFlowFinished }, { "checks", TakeFlowChecks },
                { "scope", "Complete original take page, actual saved cash and difference claims, native confirmation and committed awards, rule/formula/direct item children and specialized reward navigation. Full independent Unity rendering, disposal, failed save recovery and cold ownership. Airship entries/unlock and Windows Player remain pending." } }.ToString());
        message = "REBATE_TAKEFLOW_NATIVE_PASSED: " + TakeFlowChecks;
    }
}

public sealed partial class HomeCurrencyWindowsNativeRunner
{
    static Type TakeHomeType(string name) => Type.GetType("Zjcs.Presentation.Home." + name + ", Zjcs.Presentation.Home", true);
    static void TakeSet(object target, string name, object value) => target.GetType().GetField(name, BindingFlags.Instance | BindingFlags.NonPublic).SetValue(target, value);
    partial void SelectAdditionalExercise(ref IEnumerator exercise) => exercise = ExerciseTakeFlow();
    void TakeRequire(bool value, string message)
    { Require(value, message); Debug.Log("REBATE_TAKEFLOW_CHECK(" + (++HomeCurrencyWindowsNativeValidation.TakeFlowChecks) + "): " + message); }
    IEnumerator TakeShown(GameObject root)
    {
        active = root; popup = root.GetComponent<WorldPopupWindow>();
        Require(root.GetComponentsInChildren<MonoBehaviour>(true).All(value => value), "Every original take-flow component resolves");
        float deadline = Time.time + 8;
        while (root && (!root.activeInHierarchy || popup.State != WorldPopupWindow.EState.Show)) {
            Require(Time.time < deadline, "Native take-flow window becomes visible: " + root.name + "/" + popup.State); yield return null;
        }
        Require(root && popup.State == WorldPopupWindow.EState.Show, "Original take-flow window remains alive after showing");
        yield return null;
        var mask = canvas.GetComponentsInChildren<WorldWindowBlurMask>().Single(value => value.AttachWindow == popup);
        Require(popup.Canvas.overrideSorting && popup.Canvas.sortingOrder > canvas.sortingOrder
            && mask.Canvas.sortingOrder == popup.Canvas.sortingOrder - 1, "Original take-flow popup and blur retain their native layers");
    }
    IEnumerator TakeCloseChild(GameObject root)
    {
        active = root; popup = root.GetComponent<WorldPopupWindow>();
        yield return new WaitForSeconds(.52f);
        Click(canvas.GetComponentsInChildren<WorldWindowBlurMask>().Single(mask => mask.AttachWindow == popup).Button, new Vector2(16, 16));
        yield return WaitClosed();
    }
    IEnumerator TakeReady(PayRebateConfirmTakeDialog confirm)
    {
        float deadline = Time.time + 6;
        while (!Field<WorldStateSwitcher<bool>>(confirm, "mCanTakeStateSwitcher").State) {
            Require(Time.time < deadline, "Original confirmation delay finishes"); yield return null;
        }
        yield return null;
    }
    IEnumerator ExerciseTakeFlow()
    {
        string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        string saves = Path.Combine(work, "take-flow-saves-" + Guid.NewGuid().ToString("N"));
        var creation = CharacterCreationOfflineService.OpenDefault(saves); var profiles = new ProfileSlotCatalog(saves);
        string Read(string path) => File.ReadAllText(Path.Combine(Application.dataPath, "Official", path));
        var catalog = OfficialCharacterCatalog.Parse(Read("Character/character-progression.json"), Read("Character/item-time-limits.json"),
            Read("CharacterCreation/wardrobe.json"), Read("CharacterCreation/wardrobe-rules.json"), Read("Character/character-overview.json"));
        var resources = Resources.Load<ProfessionNativeSceneAppearanceResources>("Partners/appearance-resources");
        var config = ProfessionNativePortraitStudioResources.LoadDefault().AppearanceConfig;
        var tables = ProfessionAppearanceTables.Load(Resources.Load<TextAsset>("Combat/SceneAppearance/appearance-tables").text);
        var allTexts = new Dictionary<string, string>();
        foreach (string path in new[] { "pay-rebate-take-texts", "pay-rebate-confirmation-texts", "pay-rebate-formula-texts",
            "pay-info-table-texts", "appearance-item-detail-texts", "appearance-preview-texts", "appearance-item-icon-texts" }) {
            var asset = Resources.Load<TextAsset>("HomeAirship/Rebate/" + path);
            if (asset) foreach (var row in JObject.Parse(asset.text).Properties()) allTexts[row.Name] = (string)row.Value;
        }
        Func<string,string> text = key => allTexts.TryGetValue(key, out string value) ? value : assets.Text(key);
        LanguageManager.Initialize(new Language(allTexts));
        var previousClip = ProfessionAppearanceSkinClipBindings.Current;
        using var clipScope = OfflineUiBindingModule.Register(canvas.transform, new OfflineUiBindings {
            SkinClip = new OfflineProfessionCurrentUiSkinClipBindings(previousClip) });
        var messageType = TakeHomeType("NativeSystemMessageOwner");
        var messageRoot = new GameObject("ActualTakeSystemMessages"); messageRoot.transform.SetParent(canvas.transform, false);
        var messages = messageRoot.AddComponent(messageType);
        messageType.GetMethod("Initialize", BindingFlags.Instance | BindingFlags.NonPublic).Invoke(messages, new object[] { text });
        var messageShow = messageType.GetMethod("Show", BindingFlags.Instance | BindingFlags.NonPublic);
        int notices = 0;
        Action<string> showMessage = value => { notices++; messageShow.Invoke(messages, new object[] { value }); };
        foreach (var sex in new[] { Sex.Male, Sex.Female })
        {
            string slot = creation.CreateSlot(); var draft = creation.OpenDraft(slot); draft.name = "返利领取";
            draft.body_type = sex == Sex.Male ? "male" : "female";
            TakeRequire(creation.TryCreateCharacter(slot, draft, out string error), "Actual " + sex + " character: " + error);
            TakeRequire(creation.TrySetInitialWeapon(slot, sex == Sex.Male ? 200 : 201, out error), "Actual saved initial weapon: " + error);
            var session = OfflineMainlineProgressSession.OpenCharacter(profiles, slot); session.EnsureLocalActorIdentities();
            profile = session; slots = profiles; profileSlot = slot; profilePlayer = new OfflineHomeCurrencyPlayer(session);
            var character = new OfflineCharacterProgressionService(session, catalog);
            var sequences = new OfflineNativePlayerSequenceBindings(resources);
            var parts = new OfflineNativeUiPartBindings(config, tables.SpineSkinInfoParser,
                Resources.Load<OfflineProfessionImageCatalog>("HomeAirship/Rebate/preview-part-catalog"),
                Resources.Load<ProfessionNativeWeaponCatalog>("ProfessionUI/weapon-resources"),
                Resources.Load<ProfessionNativeWeaponTextureResources>("ProfessionUI/weapon-texture-resources"));
            var actors = new OfflinePartnerActorUiRuntime(session, character, OfficialPartnerAssetCatalog.LoadDefault(),
                new OfflineProfessionImageResourceLoader(assets.images), text, null, null, parts, sequences.CreatePose);
            parts.RegisterTextures();
            var commerceRoot = new GameObject("ActualTakeCommerce"); var runtime = commerceRoot.AddComponent<CommerceFeatureRuntime>();
            runtime.PersistentRoot = saves; runtime.OpenProfile(slot, session);
            var homeRoot = new GameObject("ActualTakeHome"); homeRoot.SetActive(false);
            var home = homeRoot.AddComponent(TakeHomeType("HomeFeatureRuntime"));
            TakeSet(home, "profile", session); TakeSet(home, "slotId", slot); TakeSet(home, "savesRoot", saves);
            TakeSet(home, "rules", Type.GetType("Zjcs.Offline.Home.OfficialHomeRules, Zjcs.Offline.Home", true).GetMethod("LoadDefault").Invoke(null, null));
            var ownerType = TakeHomeType("OfflineHomePayRebateTake");
            object Create() => Activator.CreateInstance(ownerType, new object[] { runtime, session, home, actors, sequences,
                windows, canvas, tables, (Action<AudioClip,GameObject>)Post, text, showMessage });
            GameObject Show(object owner) => (GameObject)ownerType.GetMethod("Show").Invoke(owner, null);
            bool Released(object owner) => (bool)ownerType.GetProperty("Released").GetValue(owner);
            string savePath = profiles.GetProgressPath(slot);
            var previousSound = OfficialWwiseEvent.Host;
            var zeroOwner = Create(); var zero = Show(zeroOwner); yield return TakeShown(zero);
            var zeroPanel = zero.GetComponent<PayRebateTakePanel>();
            TakeRequire(Field<WorldMultiLanguageText>(zeroPanel,"mCanGetVoucherTxt").Text == "0"
                && Field<GameObject>(zeroPanel,"mLockAwardUIRoot").activeSelf,
                "Original zero-cash page displays no available vouchers and the locked costume branch");
            Click(Field<Button>(zeroPanel,"mUnlockShowExtraEquip"));
            var lockedDetail = canvas.GetComponentsInChildren<ItemDetailDialog>(true).Single(); yield return TakeShown(lockedDetail.gameObject);
            TakeRequire(lockedDetail.ItemInfo.ClassId == (sex == Sex.Male ? 36000 : 36100),
                "The original locked-branch costume pointer opens the actual saved-body native description");
            yield return TakeCloseChild(lockedDetail.gameObject);
            Click(Field<Button>(zeroPanel,"mTakeButton"));
            var confirm = canvas.GetComponentsInChildren<PayRebateConfirmTakeDialog>(true).Single(); yield return TakeShown(confirm.gameObject);
            TakeRequire(Field<int>(confirm,"mNotifySeconds") == 3 && !Field<WorldStateSwitcher<bool>>(confirm,"mCanTakeStateSwitcher").State,
                "Actual page take pointer opens the native three-second confirmation branch");
            string saved = File.ReadAllText(savePath);
            Field<Button>(confirm,"mConfirmBtn").onClick.Invoke();
            TakeRequire(File.ReadAllText(savePath) == saved && !canvas.GetComponentsInChildren<AwardPanel>(true).Any(),
                "An early page confirmation cannot write or display an award");
            yield return TakeReady(confirm); int beforeNotice = notices;
            Click(Field<Button>(confirm,"mConfirmBtn")); yield return null;
            TakeRequire(notices == beforeNotice + 1 && confirm && zero && File.ReadAllText(savePath) == saved,
                "A no-difference page confirmation reports the actual result and leaves the native windows open");
            yield return TakeCloseChild(confirm.gameObject);
            TakeRequire(zero && windows.WindowCount == 1 && File.ReadAllText(savePath) == saved,
                "The original confirmation mask cancels back to the same take page without claiming");
            Click(zero.GetComponentsInChildren<CloseWindowBtn>(true).Single().myButton);
            yield return new WaitUntil(() => Released(zeroOwner));
            TakeRequire(!zero && windows.WindowCount == 0, "The original page back button releases the complete zero-cash owner");
            ((IDisposable)zeroOwner).Dispose();
            yield return new WaitForSeconds(4f);
            var product = runtime.Catalog.Data.vouchers.OrderByDescending(row => runtime.Catalog.MoneyCost(row.moneyCostId).currencyCost).First();
            while (runtime.CurrentCashRechargeValue < 3600)
                TakeRequire(runtime.Purchase(runtime.Quote("voucher",product.id,0),CommercePaymentMethod.CashConfirmation).Code == CommerceTransactionCode.Applied,
                    "Actual saved simulated cash reaches the original costume threshold");
            profilePlayer.SynchronizeCommittedPlayer();
            for (int round = 0; round < 2; round++)
            {
                if (round == 1) TakeRequire(runtime.Purchase(runtime.Quote("voucher",product.id,0),CommercePaymentMethod.CashConfirmation).Code == CommerceTransactionCode.Applied,
                    "A later actual order creates a new claimable difference");
                long expected = runtime.CurrentRebateVoucher - runtime.ClaimedRebateVoucherValue;
                long beforeVoucher = session.InventoryCount(16);
                var owner = Create(); var root = Show(owner); yield return TakeShown(root); yield return new WaitForSeconds(.25f);
                var panel = root.GetComponent<PayRebateTakePanel>();
                saved = File.ReadAllText(savePath);
                TakeRequire(root.GetComponentsInChildren<MonoBehaviour>(true).All(value => value)
                    && root.GetComponentInChildren<ProfessionNativeUiGraphic>(true).canvasRenderers.Count > 0,
                    "Complete original take hierarchy and actual saved character preview render with every component bound");
                TakeRequire(Field<CanvasGroup>(panel,"mCanvasGroup").alpha == 1f
                    && Field<WorldMultiLanguageText>(panel,"mGainStarValueTxt").Text == runtime.CurrentCashRechargeValue.ToString()
                    && Field<WorldMultiLanguageText>(panel,"mCanGetVoucherTxt").Text == expected.ToString()
                    && Field<GameObject>(panel,"mUnlockAwardUIRoot").activeSelf,
                    "Actual native page shows current cash, only its unclaimed voucher difference and the original unlocked branch");
                TakeRequire(Field<WorldMultiLanguageText>(panel,"mRuleText").Text.Contains("新增消费可再次补领")
                    && Field<WorldMultiLanguageText>(panel,"mRuleText").Text.Contains("【原始活动说明】"),
                    "The take page labels the confirmed incremental local rules before its preserved original activity text");
                Capture("rebate-takeflow-" + sex + "-" + round + "-page-native.png");
                if (round == 0) {
                    var rule = Field<WorldMultiLanguageText>(panel,"mRuleText");
                    var scroll = rule.GetComponentInParent<ScrollRect>();
                    TakeRequire(scroll && scroll.content.rect.height > scroll.viewport.rect.height,
                        "The complete local and original take rules retain their authored scroll viewport");
                    var area = (RectTransform)scroll.transform;
                    var point = RectTransformUtility.WorldToScreenPoint(cameraUi,area.TransformPoint(area.rect.center));
                    var drag = new PointerEventData(events) { position = point, button = PointerEventData.InputButton.Left,
                        pointerPressRaycast = new RaycastResult { module = canvas.GetComponent<GraphicRaycaster>() } };
                    var hits = new List<RaycastResult>(); events.RaycastAll(drag,hits);
                    Require(hits.Count > 0 && ExecuteEvents.GetEventHandler<IDragHandler>(hits[0].gameObject) == scroll.gameObject,
                        "The actual take rule viewport receives process-local drag input");
                    ExecuteEvents.Execute(scroll.gameObject,drag,ExecuteEvents.initializePotentialDrag);
                    ExecuteEvents.Execute(scroll.gameObject,drag,ExecuteEvents.beginDragHandler);
                    drag.position = point + new Vector2(0,1800); drag.delta = new Vector2(0,1800);
                    ExecuteEvents.Execute(scroll.gameObject,drag,ExecuteEvents.dragHandler);
                    ExecuteEvents.Execute(scroll.gameObject,drag,ExecuteEvents.endDragHandler);
                    yield return new WaitForSeconds(.8f);
                    TakeRequire(scroll.verticalNormalizedPosition >= -.001f && scroll.verticalNormalizedPosition < .05f,
                        "Native pointer drag reaches the take page's final original notice");
                    Capture("rebate-takeflow-" + sex + "-rules-bottom-native.png");
                    scroll.StopMovement(); scroll.verticalNormalizedPosition = 1f; yield return null;
                }
                Click(Field<Button>(panel,"mOpenRebateDetailBtn"));
                var table = canvas.GetComponentsInChildren<PayInfoTableDialog>(true).Single(); yield return TakeShown(table.gameObject);
                TakeRequire(windows.WindowCount == 2 && table.GetComponent<Canvas>().sortingOrder > root.GetComponent<Canvas>().sortingOrder,
                    "Actual native take rule pointer opens the shared original rule table above its owner");
                yield return TakeCloseChild(table.gameObject);
                Click(Field<Button>(panel,"mOpenRebateFormulaBtn"));
                var formula = canvas.GetComponentsInChildren<TopUpRebateFormulaDialog>(true).Single(); yield return TakeShown(formula.gameObject);
                TakeRequire(Field<WorldMultiLanguageText>(formula,"mFormulaText").Text == OfflineCashRebateRules.LoadDefault().CurrentFormula(runtime.CurrentCashRechargeValue),
                    "Actual take formula pointer retains cumulative formula while the page shows the difference");
                yield return TakeCloseChild(formula.gameObject);
                Click(Field<Button>(panel,"mClickShowExtraEquip"));
                var ordinary = canvas.GetComponentsInChildren<ItemDetailDialog>(true).Single(); yield return TakeShown(ordinary.gameObject);
                TakeRequire(ordinary.ItemInfo.ClassId == (sex == Sex.Male ? 36000 : 36100)
                    && !ordinary.GetComponent<AppearanceItemDetailDialog>(),
                    "The page's original direct costume pointer preserves its ordinary item-detail destination");
                yield return TakeCloseChild(ordinary.gameObject);
                TakeRequire(File.ReadAllText(savePath) == saved, "All take-page read-only children preserve the actual save");
                var closedOrder = new List<string>();
                Action<GameObject> observe = window => closedOrder.Add(window.name);
                windows.WindowClosed += observe;
                Click(Field<Button>(panel,"mTakeButton"));
                confirm = canvas.GetComponentsInChildren<PayRebateConfirmTakeDialog>(true).Single(); yield return TakeShown(confirm.gameObject);
                yield return TakeReady(confirm);
                Capture("rebate-takeflow-" + sex + "-" + round + "-confirmation-native.png");
                if (round == 0) {
                    beforeNotice = notices;
                    using (var locked = new FileStream(savePath,FileMode.Open,FileAccess.Read,FileShare.Read)) {
                        Click(Field<Button>(confirm,"mConfirmBtn")); yield return null;
                        TakeRequire(confirm && root && notices == beforeNotice + 1 && File.ReadAllText(savePath) == saved
                            && session.InventoryCount(16) == beforeVoucher && session.InventoryCount(36000) == 0,
                            "A real save failure leaves the page/confirmation open with inventory and receipts unchanged");
                    }
                }
                Click(Field<Button>(confirm,"mConfirmBtn"));
                yield return new WaitUntil(() => canvas.GetComponentsInChildren<AwardPanel>(true).Length == 1);
                var award = canvas.GetComponentsInChildren<AwardPanel>(true).Single(); var awardRoot = award.gameObject;
                yield return TakeShown(awardRoot);
                var awardContent = Field<AwardContent>(award,"mAwardContent");
                yield return new WaitUntil(() => awardContent.ShowItemState == AwardContent.ShowItemStateType.ShowFinished);
                TakeRequire(root && session.InventoryCount(16) == beforeVoucher + expected
                    && session.InventoryCount(36000) == 1 && session.InventoryCount(36100) == 1,
                    "Native confirmation commits the exact difference and both costumes once before displaying its award");
                TakeRequire(awardRoot.GetComponentsInChildren<ItemIconAppendAppearance>().Length == (round == 0 ? 2 : 0),
                    "Actual reward window displays costume icons only on their first entitlement");
                TakeRequire(ReferenceEquals(OfficialWwiseEvent.Host,previousSound)
                    && awardRoot.GetComponentsInChildren<ItemIcon>().All(icon => icon.ClickSound.AkEvent.InstanceHost != null),
                    "Actual page icons bind their own sound service while retaining the shared scene sound host");
                yield return new WaitForSeconds(4f);
                Capture("rebate-takeflow-" + sex + "-" + round + "-awards-native.png");
                saved = File.ReadAllText(savePath);
                Click(awardRoot.GetComponentsInChildren<ItemIcon>().Single(icon => icon.myInfo.ClassId == 16).Button);
                ordinary = canvas.GetComponentsInChildren<ItemDetailDialog>(true).Single(); yield return TakeShown(ordinary.gameObject);
                TakeRequire(ordinary.ItemInfo.ClassId == 16 && !ordinary.GetComponent<AppearanceItemDetailDialog>(),
                    "The committed voucher icon opens its actual ordinary native details");
                yield return TakeCloseChild(ordinary.gameObject);
                if (round == 0) foreach (int id in new[] { 36000, 36100 }) {
                    Click(awardRoot.GetComponentsInChildren<ItemIconAppendAppearance>().Single(icon => icon.myInfo.ClassId == id).Button);
                    var detail = canvas.GetComponentsInChildren<AppearanceItemDetailDialog>(true).Single(); yield return TakeShown(detail.gameObject);
                    beforeNotice = notices; Click(Field<Button>(detail,"mTryDressBtn"));
                    if (id == (sex == Sex.Male ? 36000 : 36100)) {
                        var preview = canvas.GetComponentsInChildren<PreviewAppearanceDialog>(true).Single(); yield return TakeShown(preview.gameObject);
                        var model = preview.GetComponentInChildren<PreviewAppearance>(true);
                        Click(Field<Button>(model,"mChangeAnimBtn")); yield return new WaitForSeconds(.25f);
                        TakeRequire(preview.GetComponentInChildren<ProfessionNativeUiGraphic>().AnimationState.GetCurrent(0).Animation.Name == "map/run_01",
                            "The actual claimed costume opens the original preview and changes the real character animation");
                        Capture("rebate-takeflow-" + sex + "-preview-native.png");
                        yield return TakeCloseChild(preview.gameObject);
                    }
                    else {
                        yield return new WaitForSeconds(.25f);
                        TakeRequire(notices == beforeNotice + 1 && !canvas.GetComponentsInChildren<PreviewAppearanceDialog>(true).Any(),
                            "The other claimed body type retains its native rejection and detail parent");
                    }
                    yield return TakeCloseChild(detail.gameObject);
                }
                TakeRequire(File.ReadAllText(savePath) == saved && windows.WindowCount == 2,
                    "Viewing the real reward returns to the live award/page pair without re-awarding or writing");
                if (sex == Sex.Female && round == 0) {
                    Click(awardRoot.GetComponentsInChildren<ItemIconAppendAppearance>().Single(icon => icon.myInfo.ClassId == 36100).Button);
                    var disposingDetail = canvas.GetComponentsInChildren<AppearanceItemDetailDialog>(true).Single(); yield return TakeShown(disposingDetail.gameObject);
                    Click(Field<Button>(disposingDetail,"mTryDressBtn"));
                    var disposingPreview = canvas.GetComponentsInChildren<PreviewAppearanceDialog>(true).Single(); yield return TakeShown(disposingPreview.gameObject);
                    ((IDisposable)owner).Dispose();
                    yield return new WaitUntil(() => Released(owner));
                    windows.WindowClosed -= observe;
                    TakeRequire(!root && !awardRoot && !disposingDetail && !disposingPreview && windows.WindowCount == 0
                        && File.ReadAllText(savePath) == saved,
                        "Disposing the complete page with a live award/detail/preview closes every native layer before releasing its icon owner");
                    continue;
                }
                yield return new WaitUntil(() => Field<bool>(award,"mCanClose"));
                Click(Field<Button>(award,"mCloseBtn"),new Vector2(16,16));
                yield return new WaitUntil(() => Released(owner));
                windows.WindowClosed -= observe;
                TakeRequire(!root && !awardRoot && windows.WindowCount == 0 && subscribers == 0,
                    "Closing the actual award closes its native take page and releases its icon/window owners");
                TakeRequire(closedOrder.Count >= 3 && closedOrder[0].StartsWith("PayRebateConfirmTakeDialog")
                    && closedOrder[closedOrder.Count-2].StartsWith("AwardPanel") && closedOrder.Last().StartsWith("PayRebateTakePanel"),
                    "Native success closes confirmation, then award, then take page in the original order");
                ((IDisposable)owner).Dispose();
            }
            TakeRequire(runtime.Purchase(runtime.Quote("voucher",product.id,0),CommercePaymentMethod.CashConfirmation).Code == CommerceTransactionCode.Applied,
                "Another actual cash order leaves an unclaimed difference for stale-window validation");
            var staleOwner = Create(); var stale = Show(staleOwner); yield return TakeShown(stale);
            Click(Field<Button>(stale.GetComponent<PayRebateTakePanel>(),"mTakeButton"));
            confirm = canvas.GetComponentsInChildren<PayRebateConfirmTakeDialog>(true).Single(); yield return TakeShown(confirm.gameObject);
            saved = File.ReadAllText(savePath); runtime.CloseProfile(); runtime.OpenProfile(slot,session);
            ownerType.GetMethod("Tick").Invoke(staleOwner,null);
            yield return new WaitUntil(() => Released(staleOwner));
            TakeRequire(!stale && !confirm && windows.WindowCount == 0 && File.ReadAllText(savePath) == saved,
                "Reopening the same slot invalidates the old page and closes its live confirmation without claiming");
            long savedVoucher = session.InventoryCount(16), savedClaimed = runtime.ClaimedRebateVoucherValue,
                savedCash = runtime.CurrentCashRechargeValue;
            parts.Dispose(); actors.Dispose(); sequences.Dispose(); profilePlayer.Dispose(); profilePlayer = null;
            runtime.CloseProfile(); UnityEngine.Object.Destroy(homeRoot); yield return null;
            var restored = OfflineMainlineProgressSession.OpenCharacter(profiles,slot);
            TakeRequire(restored.InventoryCount(36000) == 1 && restored.InventoryCount(36100) == 1,
                "Cold restoration retains both once-only costumes after the complete native take and difference flows");
            runtime.OpenProfile(slot,restored);
            TakeRequire(restored.InventoryCount(16) == savedVoucher && runtime.ClaimedRebateVoucherValue == savedClaimed
                && runtime.CurrentCashRechargeValue == savedCash && runtime.CurrentRebateVoucher > savedClaimed,
                "Cold reopening restores the exact voucher balance and claim/cash ledgers while preserving the later unclaimed difference");
            runtime.CloseProfile(); UnityEngine.Object.Destroy(commerceRoot); yield return null;
        }
        UnityEngine.Object.Destroy(messageRoot); yield return null;
        TakeRequire(errors == 0,"Complete native take/confirmation/award navigation produces no runtime errors");
        HomeCurrencyWindowsNativeValidation.TakeFlowFinished = true;
    }
}
