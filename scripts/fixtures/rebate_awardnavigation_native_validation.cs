using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using Newtonsoft.Json.Linq;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.AppearancePreviewUI;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.Commerce;
using Zjcs.Offline.HomeAppearanceItems;
using Zjcs.Offline.HomeUI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.AppearanceDetailUI;
using Zjcs.Official.AppearancePreviewUI;
using Zjcs.Official.HomeAwardUI;
using Zjcs.Official.HomeCartWindowsUI;
using Zjcs.Official.ItemAppearanceUI;
using Zjcs.Official.ItemDetailUI;
using Zjcs.Official.PartnersUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Presentation.Commerce;
using Current = Zjcs.Official.CombatAppearance;
using ItemInfo = Zjcs.Official.HomeAwardUI.ItemInfo;

public static partial class HomeCurrencyWindowsNativeValidation
{
    internal static int AwardNavigationChecks;
    internal static bool AwardNavigationFinished;
    static partial void AdditionalResult(ref string message)
    {
        File.WriteAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "rebate-awardnavigation-result.json"),
            new JObject { { "passed", AwardNavigationFinished }, { "checks", AwardNavigationChecks },
                { "scope", "Actual cash/difference claims displayed by the original award panel; both costume icons enter their native detail, body rejection and try-on, nested preview icon details return through every parent. Real models, initialization callbacks, profile protection, disposal and cold receipts. Full take/confirmation and Airship entry remain pending." } }.ToString());
        message = "REBATE_AWARDNAVIGATION_NATIVE_PASSED: " + AwardNavigationChecks;
    }
}

public sealed partial class HomeCurrencyWindowsNativeRunner
{
    static Type NavigationHomeType(string name) => Type.GetType("Zjcs.Presentation.Home." + name + ", Zjcs.Presentation.Home", true);
    static void NavigationSet(object target, string name, object value) => target.GetType().GetField(name, BindingFlags.Instance | BindingFlags.NonPublic).SetValue(target, value);
    partial void SelectAdditionalExercise(ref IEnumerator exercise) => exercise = ExerciseAwardNavigation();
    void NavRequire(bool value, string message)
    { Require(value, message); Debug.Log("REBATE_AWARDNAVIGATION_CHECK(" + (++HomeCurrencyWindowsNativeValidation.AwardNavigationChecks) + "): " + message); }
    IEnumerator NavigationClose(GameObject root)
    {
        active = root; popup = root.GetComponent<WorldPopupWindow>();
        yield return new WaitForSeconds(.52f);
        Click(canvas.GetComponentsInChildren<WorldWindowBlurMask>().Single(mask => mask.AttachWindow == popup).Button, new Vector2(16, 16));
        yield return WaitClosed();
    }
    IEnumerator ExerciseAwardNavigation()
    {
        string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        string saves = Path.Combine(work, "award-navigation-saves-" + Guid.NewGuid().ToString("N"));
        var creation = CharacterCreationOfflineService.OpenDefault(saves); var profiles = new ProfileSlotCatalog(saves);
        string Read(string path) => File.ReadAllText(Path.Combine(Application.dataPath, "Official", path));
        var catalog = OfficialCharacterCatalog.Parse(Read("Character/character-progression.json"), Read("Character/item-time-limits.json"),
            Read("CharacterCreation/wardrobe.json"), Read("CharacterCreation/wardrobe-rules.json"), Read("Character/character-overview.json"));
        var resources = Resources.Load<ProfessionNativeSceneAppearanceResources>("Partners/appearance-resources");
        var config = ProfessionNativePortraitStudioResources.LoadDefault().AppearanceConfig;
        var tables = ProfessionAppearanceTables.Load(Resources.Load<TextAsset>("Combat/SceneAppearance/appearance-tables").text);
        var images = Resources.Load<OfflineProfessionImageCatalog>("HomeAirship/Rebate/RebateItemImages");
        var texts = JObject.Parse(OfficialAppearanceDetailAssets.LoadDefault().texts.text).Properties().ToDictionary(row => row.Name, row => (string)row.Value);
        foreach (var row in JObject.Parse(OfficialAppearancePreviewAssets.LoadDefault().texts.text).Properties()) texts[row.Name] = (string)row.Value;
        foreach (var row in JObject.Parse(Resources.Load<TextAsset>("HomeAirship/Rebate/rebate-item-details").text)["Texts"])
            texts[(string)row["Key"]] = (string)row["Value"];
        Func<string, string> text = key => texts.TryGetValue(key, out var value) ? value : assets.Text(key);
        using var clipScope = OfflineUiBindingModule.Register(canvas.transform, new OfflineUiBindings {
            SkinClip = new OfflineProfessionCurrentUiSkinClipBindings(ProfessionAppearanceSkinClipBindings.Current)
        });
        var messageType = NavigationHomeType("NativeSystemMessageOwner");
        var messages = canvas.gameObject.AddComponent(messageType);
        messageType.GetMethod("Initialize", BindingFlags.Instance | BindingFlags.NonPublic).Invoke(messages, new object[] { text });
        var messageShow = messageType.GetMethod("Show", BindingFlags.Instance | BindingFlags.NonPublic);
        foreach (var sex in new[] { Sex.Male, Sex.Female })
        {
            string slot = creation.CreateSlot(); var draft = creation.OpenDraft(slot); draft.name = "奖励导航";
            draft.body_type = sex == Sex.Male ? "male" : "female";
            NavRequire(creation.TryCreateCharacter(slot, draft, out string error), "Actual " + sex + " profile creation: " + error);
            NavRequire(creation.TrySetInitialWeapon(slot, sex == Sex.Male ? 200 : 201, out error), "Actual initial weapon: " + error);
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
            var commerceRoot = new GameObject("ActualNavigationCash"); var runtime = commerceRoot.AddComponent<CommerceFeatureRuntime>();
            runtime.PersistentRoot = saves; runtime.OpenProfile(slot, session);
            var homeRoot = new GameObject("ActualNavigationIcons"); homeRoot.SetActive(false);
            var home = homeRoot.AddComponent(NavigationHomeType("HomeFeatureRuntime"));
            NavigationSet(home, "profile", session); NavigationSet(home, "slotId", slot); NavigationSet(home, "savesRoot", saves);
            NavigationSet(home, "rules", Type.GetType("Zjcs.Offline.Home.OfficialHomeRules, Zjcs.Offline.Home", true).GetMethod("LoadDefault").Invoke(null, null));
            object items = Activator.CreateInstance(NavigationHomeType("OfflineHomeBedAwards"), new object[] {
                home, canvas, (Action<AudioClip, GameObject>)Post, new[] { 16, 36000, 36100 }, images });
            var factory = new OfflineHomeAppearanceItemIcons(() => actors.PlayerAppearance.MainPlayer.Sex, () => DateTime.UtcNow);
            items.GetType().GetProperty("ExtraItemInfo").SetValue(items, (Func<int, ItemInfo>)factory.TryGetInfo);
            items.GetType().GetProperty("ExtraItemIconPrefab").SetValue(items, (Func<ItemInfo, GameObject>)factory.TryGetPrefab);
            items.GetType().GetProperty("BindExtraItemIcon").SetValue(items, (Action<ItemIcon>)factory.BindIcon);
            items.GetType().GetProperty("TryExtraText").SetValue(items, (Func<string, string>)factory.TryText);
            items.GetType().GetProperty("ExtraAudioClip").SetValue(items, (Func<uint, AudioClip>)factory.TrySound);
            var getIcon = items.GetType().GetMethod("GetIcon", new[] { typeof(ItemInfo), typeof(Transform) });
            var recycle = items.GetType().GetMethod("RecycleIcon"); var previousSound = OfficialWwiseEvent.Host;
            OfficialWwiseEvent.Host = (IProfessionSoundHost)items;
            var previewIcons = new OfflineAppearancePreviewIcons((id, parent) => (ItemIcon)getIcon.Invoke(items, new object[] { factory.TryGetInfo(id), parent }),
                icon => recycle.Invoke(items, new object[] { icon }));
            var previewServices = new OfflineAppearancePreviewServices(actors.PlayerAppearance, tables, factory.TryGetInfo,
                id => factory.TryGetInfo(id)?.PartInfo as AppendAppearanceInfo,
                (graphic, name, loop) => graphic.GetComponent<Current.AppearanceUI>().PlayAnimation(name, loop));
            IItemDetailBindings Definitions(Func<GameObject, Transform, GameObject> instantiate) => (IItemDetailBindings)Activator.CreateInstance(
                NavigationHomeType("OfflineNativeItemDetails"), BindingFlags.Instance | BindingFlags.NonPublic, null,
                new object[] { "HomeAirship/Rebate/rebate-item-details", (IProfessionItemIconContext)items,
                    new OfflineProfessionImageResourceLoader(images), instantiate, (Action<GameObject>)windows.Close, text, null }, null);
            int callbacks = 0, notices = 0, changes = 0;
            var navigator = new OfflineAppearanceItemWindows(windows, factory, previewServices, previewIcons,
                root => { actors.BindTree(root); sequences.BindTree(root); }, Definitions, text,
                value => { notices++; messageShow.Invoke(messages, new object[] { value }); });
            navigator.Changed += () => changes++;
            items.GetType().GetProperty("OpenItemDetail").SetValue(items,
                (Action<IProfessionItemInfo, IWindowOperator, long, Action<GameObject>>)((info, owner, required, ready) => {
                    NavRequire(navigator.TryOpen(info, owner, required, root => {
                        NavRequire(root.activeInHierarchy && root.GetComponent<ItemDetailDialog>().ItemInfo.ClassId == info.ClassId,
                            "Original popup callback observes the initialized native detail");
                        callbacks++; ready?.Invoke(root);
                    }), "The shared native factory destination accepts the selected committed costume");
                }));
            var catalogItems = (IHomeAwardCatalog)items;
            NavRequire(!navigator.TryOpen(catalogItems.GetItemInfo(16), null, 0, null) && navigator.Count == 0,
                "Non-appearance items retain their original caller-owned detail route");
            var awardServices = (IHomeAwardPanelServices)Activator.CreateInstance(NavigationHomeType("OfflineHomeAwardPanelServices"), new object[] {
                (Func<bool>)(() => runtime.OwnsProfile(session)), (IHomeAwardItemServices)items,
                (Func<int, bool>)Delegate.CreateDelegate(typeof(Func<int, bool>), items, "IsIgnoreShowAward"),
                (Func<int, bool>)(_ => false), (Action<GameObject>)(_ => { throw new InvalidOperationException("No costume reward use action."); }),
                (Action<GameObject>)windows.Close });
            var itemText = (Func<string, string>)Delegate.CreateDelegate(typeof(Func<string, string>), items, "Text");
            object awards = Activator.CreateInstance(NavigationHomeType("OfflineHomeAwardPanel"), new object[] { windows, awardServices, itemText });
            var product = runtime.Catalog.Data.vouchers.OrderByDescending(row => runtime.Catalog.MoneyCost(row.moneyCostId).currencyCost).First();
            while (runtime.CurrentCashRechargeValue < 3600)
                NavRequire(runtime.Purchase(runtime.Quote("voucher", product.id, 0), CommercePaymentMethod.CashConfirmation).Code == CommerceTransactionCode.Applied,
                    "Actual saved simulated cash reaches the original costume threshold");
            var receipt = runtime.ClaimCashRebate(); profilePlayer.SynchronizeCommittedPlayer();
            NavRequire(receipt.Code == CommerceTransactionCode.Applied && receipt.Rewards.Count == 3
                && receipt.Rewards[36000] == 1 && receipt.Rewards[36100] == 1, "Actual atomic claim grants both costumes once and the voucher award");
            string saved = File.ReadAllText(profiles.GetProgressPath(slot));
            string originalAppearance = Newtonsoft.Json.JsonConvert.SerializeObject(actors.PlayerAppearance.MainPlayer.AppearanceData);
            var rows = receipt.Rewards.Select(row => new AwardData { Catalog = catalogItems, AwardId = row.Key, Amount = row.Value }).ToList();
            var awardRoot = (GameObject)awards.GetType().GetMethod("Show").Invoke(awards, new object[] { rows, null, null });
            yield return Open(awardRoot);
            var panel = awardRoot.GetComponent<AwardPanel>(); var content = Field<AwardContent>(panel, "mAwardContent");
            yield return new WaitUntil(() => content.ShowItemState == AwardContent.ShowItemStateType.ShowFinished);
            NavRequire(awardRoot.GetComponentsInChildren<ItemIconAppendAppearance>().Length == 2, "Both actual costume rewards render their original factory icons");
            Capture("award-navigation-" + sex + "-awards-native.png");
            foreach (int id in new[] { 36000, 36100 })
            {
                int before = callbacks;
                Click(awardRoot.GetComponentsInChildren<ItemIconAppendAppearance>().Single(icon => icon.myInfo.ClassId == id).Button);
                var detail = canvas.GetComponentsInChildren<AppearanceItemDetailDialog>(true).Single().gameObject;
                yield return Open(detail);
                NavRequire(callbacks == before + 1 && navigator.Count == 1 && windows.WindowCount == 2 && awardRoot.activeInHierarchy,
                    "Award pointer opens the native initialized appearance detail above its live reward parent");
                int beforeNotice = notices;
                Click(Field<Button>(detail.GetComponent<AppearanceItemDetailDialog>(), "mTryDressBtn"));
                bool ownBody = id == (sex == Sex.Male ? 36000 : 36100);
                if (ownBody)
                {
                    var preview = canvas.GetComponentsInChildren<PreviewAppearanceDialog>(true).Single().gameObject;
                    yield return Open(preview); yield return new WaitForSeconds(.25f);
                    var appearance = preview.GetComponentInChildren<PreviewAppearance>(true);
                    NavRequire(navigator.Count == 2 && windows.WindowCount == 3 && Field<AppearanceData>(appearance, "mAppearanceData").AppendAppearanceDict[SkinType.body] == id,
                        "Original award/detail try-dress pointer previews the committed costume in its cloned native model");
                    Click(Field<Button>(appearance, "mChangeAnimBtn")); yield return new WaitForSeconds(.2f);
                    NavRequire(preview.GetComponentInChildren<ProfessionNativeUiGraphic>().AnimationState.GetCurrent(0).Animation.Name == "map/run_01",
                        "The real award preview retains its original animation change");
                    Capture("award-navigation-" + sex + "-preview-native.png");
                    Click(preview.GetComponentsInChildren<ItemIconAppendAppearance>().Single().Button);
                    var nested = canvas.GetComponentsInChildren<AppearanceItemDetailDialog>(true).Single(value => value.gameObject != detail).gameObject;
                    yield return Open(nested);
                    NavRequire(navigator.Count == 3 && windows.WindowCount == 4 && callbacks == before + 2,
                        "Preview icon opens another initialized native detail while every original parent remains alive");
                    yield return NavigationClose(nested); yield return NavigationClose(preview);
                    NavRequire(navigator.Count == 1 && windows.WindowCount == 2 && detail && awardRoot,
                        "Native close returns through preview to the same award-owned detail");
                }
                else
                {
                    yield return new WaitForSeconds(.35f);
                    var messageText = (TMPro.TextMeshProUGUI)messageType.GetProperty("Text", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(messages);
                    NavRequire(notices == beforeNotice + 1 && messageText.text == text("ui_appearance_gift_not_try")
                        && navigator.Count == 1 && windows.WindowCount == 2, "Opposite-body reward preserves its native detail and localized rejection without opening a preview");
                    Capture("award-navigation-" + sex + "-rejection-native.png");
                }
                yield return NavigationClose(detail);
                NavRequire(navigator.Count == 0 && windows.WindowCount == 1 && File.ReadAllText(profiles.GetProgressPath(slot)) == saved
                    && Newtonsoft.Json.JsonConvert.SerializeObject(actors.PlayerAppearance.MainPlayer.AppearanceData) == originalAppearance,
                    "Viewing the real committed reward never re-awards, equips or changes the saved appearance");
            }
            int selectedCostume = sex == Sex.Male ? 36000 : 36100;
            NavRequire(navigator.TryOpen(factory.TryGetInfo(selectedCostume), panel, 0, null),
                "A live actual award owner can reopen its native appearance navigation");
            var disposingDetail = canvas.GetComponentsInChildren<AppearanceItemDetailDialog>(true).Single().gameObject;
            yield return Open(disposingDetail);
            Click(Field<Button>(disposingDetail.GetComponent<AppearanceItemDetailDialog>(), "mTryDressBtn"));
            var disposingPreview = canvas.GetComponentsInChildren<PreviewAppearanceDialog>(true).Single().gameObject;
            yield return Open(disposingPreview);
            navigator.Dispose(); navigator.Dispose();
            float disposeDeadline = Time.time + 5;
            while (!navigator.Released) { Require(Time.time < disposeDeadline, "Native navigation disposal finishes"); yield return null; }
            yield return null;
            NavRequire(!disposingDetail && !disposingPreview && windows.WindowCount == 1 && awardRoot
                && File.ReadAllText(profiles.GetProgressPath(slot)) == saved,
                "Active native detail and preview finish closing before the shared group releases; actual award parent and save remain intact");
            yield return new WaitUntil(() => Field<bool>(panel, "mCanClose"));
            active = awardRoot; popup = awardRoot.GetComponent<WorldPopupWindow>(); Click(Field<Button>(panel, "mCloseBtn"), new Vector2(16, 16)); yield return WaitClosed();
            NavRequire(windows.WindowCount == 0 && changes > 0, "The original award close releases all native children and reports navigation lifetime changes");
            NavRequire(runtime.Purchase(runtime.Quote("voucher", product.id, 0), CommercePaymentMethod.CashConfirmation).Code == CommerceTransactionCode.Applied,
                "Further actual cash permits an additional difference claim");
            var difference = runtime.ClaimCashRebate();
            NavRequire(difference.Code == CommerceTransactionCode.Applied && difference.Rewards.Count == 1 && difference.Rewards.ContainsKey(16)
                && session.InventoryCount(36000) == 1 && session.InventoryCount(36100) == 1, "Following difference claims keep both costume quantities at one");
            navigator.Dispose(); navigator.Dispose();
            NavRequire(navigator.Released, "Disposing an idle shared window group releases its window subscriptions");
            ((IDisposable)awards).Dispose(); ((IDisposable)items).Dispose(); OfficialWwiseEvent.Host = previousSound;
            parts.Dispose(); actors.Dispose(); sequences.Dispose(); profilePlayer.Dispose(); profilePlayer = null;
            runtime.CloseProfile(); UnityEngine.Object.Destroy(commerceRoot); UnityEngine.Object.Destroy(homeRoot); yield return null;
            var restored = OfflineMainlineProgressSession.OpenCharacter(profiles, slot);
            NavRequire(restored.InventoryCount(36000) == 1 && restored.InventoryCount(36100) == 1,
                "Cold restoration preserves the exact committed costume rewards after complete native navigation");
        }
        UnityEngine.Object.Destroy(messages); yield return null;
        NavRequire(errors == 0, "The full actual reward-to-detail-to-preview chain produces no runtime errors");
        HomeCurrencyWindowsNativeValidation.AwardNavigationFinished = true;
    }
}
