using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using Newtonsoft.Json.Linq;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.Commerce;
using Zjcs.Offline.HomeActivityEntryUI;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.HomeRebateEntries;
using Zjcs.Offline.HomeUI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.HomeActivityEntryUI;
using Zjcs.Official.HomeFunctionMenuUI;
using Zjcs.Official.HomeHudUI;
using Zjcs.Official.HomeHudInfrastructureUI;
using Zjcs.Official.HomeCartWindowsUI;
using Zjcs.Official.PayRebatePageUI;
using Zjcs.Official.PayRebateUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Presentation.Commerce;
using NativeTip = Zjcs.Official.PartnersUI;

public static partial class HomeCurrencyWindowsNativeValidation
{
    internal static int EntryChecks;
    internal static bool EntryFinished;
    static partial void AdditionalResult(ref string message)
    {
        File.WriteAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "rebate-entries-result.json"),
            new JObject { { "passed", EntryFinished }, { "checks", EntryChecks },
                { "scope", "Original activity panel/wrapper and rebate entry widgets, actual saved personal gates and cash differences, native red-dot priority, real native intro/take/confirmation/award composition, pooling and disposal. Production home menu/billboard wiring and Windows Player remain pending." } }.ToString());
        message = "REBATE_ENTRIES_NATIVE_PASSED: " + EntryChecks;
    }
}

public sealed partial class HomeCurrencyWindowsNativeRunner
{
    sealed class EntryPointerLease : IDisposable
    {
        Action release;
        public EntryPointerLease(Action release) { this.release = release; }
        public void Dispose() { var action = release; release = null; action?.Invoke(); }
    }
    sealed class EntryPlayer : IHomePlayerUiServices, IProfessionTipDotSystem
    {
        public bool HasPlayer { get; set; } = true;
        public bool ManagerAvailable => true;
        public UnityEvent OnPlayerUpdate { get; } = new UnityEvent();
        public NativeTip.TipDotSystem GraphSystem;
        public IProfessionTipDotSystem TipDotSystem => GraphSystem == null ? this : GraphSystem;
        public bool IsShowTipDot { get; private set; } = true;
        public bool TempLimitShowTip => false;
        public Action OnTipDotShowChanged { get; set; }
        public SafeAction OnTipDotSystemInited { get; set; } = new SafeAction();
        public SafeAction OnTipDotSystemPreClear { get; set; } = new SafeAction();
        public TipDotGraphType? GetGraphType(string name) => throw new InvalidOperationException("The original rebate widgets have no selected graph node: " + name);
        public void SetVisible(bool value) { IsShowTipDot = value; OnTipDotShowChanged?.Invoke(); GraphSystem?.SetShowTipDot(value); }
    }
    static Type EntryHomeType(string name) => Type.GetType("Zjcs.Presentation.Home." + name + ", Zjcs.Presentation.Home", true);
    static void EntrySet(object value, string name, object data) => value.GetType().GetField(name, BindingFlags.Instance | BindingFlags.NonPublic).SetValue(value, data);
    static T EntryField<T>(object value, string name)
    {
        for (var type = value.GetType(); type != null; type = type.BaseType) {
            var field = type.GetField(name, BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.DeclaredOnly);
            if (field != null) return (T)field.GetValue(value);
        }
        throw new MissingFieldException(value.GetType().Name, name);
    }
    partial void SelectAdditionalExercise(ref IEnumerator exercise) => exercise = ExerciseEntries();
    void EntryRequire(bool value, string message)
    { Require(value, message); Debug.Log("REBATE_ENTRIES_CHECK(" + (++HomeCurrencyWindowsNativeValidation.EntryChecks) + "): " + message); }
    IEnumerator EntryShown(GameObject value)
    {
        active = value; popup = value.GetComponent<WorldPopupWindow>();
        float deadline = Time.time + 8;
        while (value && popup.State != WorldPopupWindow.EState.Show) {
            Require(Time.time < deadline, "The original entry popup reaches its shown state"); yield return null;
        }
        Require(value && value.GetComponentsInChildren<MonoBehaviour>(true).All(item => item), "All original entry-popup scripts resolve");
        yield return null;
    }

    IEnumerator ExerciseEntries()
    {
        string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        string saves = Path.Combine(work, "entry-native-saves-" + Guid.NewGuid().ToString("N"));
        var creation = CharacterCreationOfflineService.OpenDefault(saves); var profiles = new ProfileSlotCatalog(saves);
        string Read(string path) => File.ReadAllText(Path.Combine(Application.dataPath, "Official", path));
        var characterCatalog = OfficialCharacterCatalog.Parse(Read("Character/character-progression.json"), Read("Character/item-time-limits.json"),
            Read("CharacterCreation/wardrobe.json"), Read("CharacterCreation/wardrobe-rules.json"), Read("Character/character-overview.json"));
        var resources = Resources.Load<ProfessionNativeSceneAppearanceResources>("Partners/appearance-resources");
        var config = ProfessionNativePortraitStudioResources.LoadDefault().AppearanceConfig;
        var tables = ProfessionAppearanceTables.Load(Resources.Load<TextAsset>("Combat/SceneAppearance/appearance-tables").text);
        var allTexts = new Dictionary<string, string>();
        foreach (string path in new[] { "pay-rebate-introduction-texts", "pay-rebate-take-texts", "pay-rebate-confirmation-texts" })
            foreach (var row in JObject.Parse(Resources.Load<TextAsset>("HomeAirship/Rebate/" + path).text).Properties()) allTexts[row.Name] = (string)row.Value;
        foreach (var row in JObject.Parse(Resources.Load<TextAsset>("HomeActivities/Rebate/entry-texts").text).Properties()) allTexts[row.Name] = (string)row.Value;
        Func<string, string> text = key => allTexts.TryGetValue(key, out string result) ? result : assets.Text(key);
        LanguageManager.Initialize(new Language(allTexts));
        using var clipScope = OfflineUiBindingModule.Register(canvas.transform, new OfflineUiBindings {
            SkinClip = new OfflineProfessionCurrentUiSkinClipBindings(ProfessionAppearanceSkinClipBindings.Current) });
        string slot = creation.CreateSlot(); var draft = creation.OpenDraft(slot); draft.name = "原生活动入口";
        EntryRequire(creation.TryCreateCharacter(slot, draft, out string error), "Create the actual isolated entry character: " + error);
        EntryRequire(creation.TrySetInitialWeapon(slot, 200, out error), "Commit its actual initial weapon: " + error);
        var selected = OfflineMainlineProgressSession.OpenCharacter(profiles, slot); selected.EnsureLocalActorIdentities();
        profile = selected; slots = profiles; profileSlot = slot; profilePlayer = new OfflineHomeCurrencyPlayer(selected);
        var character = new OfflineCharacterProgressionService(selected, characterCatalog);
        var sequences = new OfflineNativePlayerSequenceBindings(resources);
        var parts = new OfflineNativeUiPartBindings(config, tables.SpineSkinInfoParser,
            Resources.Load<OfflineProfessionImageCatalog>("HomeAirship/Rebate/preview-part-catalog"),
            Resources.Load<ProfessionNativeWeaponCatalog>("ProfessionUI/weapon-resources"),
            Resources.Load<ProfessionNativeWeaponTextureResources>("ProfessionUI/weapon-texture-resources"));
        var actors = new OfflinePartnerActorUiRuntime(selected, character, OfficialPartnerAssetCatalog.LoadDefault(),
            new OfflineProfessionImageResourceLoader(assets.images), text, null, null, parts, sequences.CreatePose); parts.RegisterTextures();
        var commerceRoot = new GameObject("ActualEntryCommerce"); var commerce = commerceRoot.AddComponent<CommerceFeatureRuntime>(); commerce.PersistentRoot = saves; commerce.OpenProfile(slot, selected);
        var homeRoot = new GameObject("ActualEntryHome"); homeRoot.SetActive(false); var home = homeRoot.AddComponent(EntryHomeType("HomeFeatureRuntime"));
        EntrySet(home, "profile", selected); EntrySet(home, "slotId", slot); EntrySet(home, "savesRoot", saves);
        EntrySet(home, "rules", Type.GetType("Zjcs.Offline.Home.OfficialHomeRules, Zjcs.Offline.Home", true).GetMethod("LoadDefault").Invoke(null, null));
        var introType = EntryHomeType("OfflineHomePayRebateIntroduction");
        object intro = Activator.CreateInstance(introType, new object[] { commerce, selected, actors, sequences, windows, this,
            (Func<Action<Vector2>, IDisposable>)(_ => new EntryPointerLease(() => { })), cameraUi, text, (Action<string>)(value => { throw new InvalidOperationException(value); }) });
        var takeType = EntryHomeType("OfflineHomePayRebateTake"); object takeOwner = null;
        GameObject opened = null;
        var session = commerce.Session; var availability = new CommerceCashRebateAvailability(commerce);
        using var conditions = new OfflineHomeHudConditions(selected, OfficialCurrentHomeRuleAssetCatalog.LoadDefault(),
            OfficialPartnerAssetCatalog.LoadDefault().Conditions, 0, _ => false, () => false, () => false);
        using var state = new OfflineHomeRebateEntryState(conditions, () => commerce.IsOpen && ReferenceEquals(session, commerce.Session),
            () => availability.HasPending, type => {
                if (type == ActivityEntryType.TopUpRebate) opened = (GameObject)introType.GetMethod("Show").Invoke(intro, null);
                else {
                    takeOwner = Activator.CreateInstance(takeType, new object[] { commerce, selected, home, actors, sequences, windows,
                        canvas, tables, (Action<AudioClip, GameObject>)Post, text, (Action<string>)(value => { throw new InvalidOperationException(value); }) });
                    opened = (GameObject)takeType.GetMethod("Show").Invoke(takeOwner, null);
                }
            });
        var player = new EntryPlayer();
        var languageType = EntryHomeType("OfflineHomeNativeLanguage");
        var language = (ILanguageTypeService)Activator.CreateInstance(languageType);
        var groups = (Zjcs.Official.World.Map13MiniMap.LanguageGroupConfig)languageType.GetMethod("CreateGroups").Invoke(null, null);
        using var owner = new OfflineHomeRebateActivityWindow(windows, state, player, language, groups, text, value => { throw new InvalidOperationException(value); });
        EntryRequire(owner.ActivityEntryDatas.Count == 0, "The actual fresh character has no personally unlocked entry");
        var tipGraph = Resources.Load<TipDotNodeGraph>("HomeActivities/Rebate/ActivityTipGraph");
        EntryRequire(tipGraph && tipGraph.nodes.Count == 9 && tipGraph.nodes.All(value => value),
            "All nine original Activity graph nodes load with their actual native relation objects");
        var graphHandler = new NativeTip.TipDotGraphHandler(name => name == tipGraph.name ? tipGraph : throw new InvalidOperationException(name));
        var graphBans = new NativeTip.TipDotBanManager(Array.Empty<NativeTip.ITipDotBanStrategy>());
        NativeTip.TipDotNodeManager graphManager = null;
        var originalNodes = new List<TipDotNodeBase>();
        var graphFactory = new NativeTip.TipDotNodeFactory(graphHandler.GetNodeGraph, node => {
            node.NodeManager = graphManager; node.TipDotBanManager = graphBans; originalNodes.Add(node);
            if (node is TipDotActivityEntryHasTipConditionNode condition) condition.Services = owner;
            if (node is TipDotLinkActivityNode link) link.Services = owner;
        });
        var graphDefinitions = new[] { new NativeTip.PartnerTipDotGraphInfo {
            GraphName = tipGraph.name, GraphType = tipGraph.Type, GraphScope = tipGraph.Scope } };
        var graphBindings = new NativeTip.PartnerTipDotRuntimeBindings(() => player.HasPlayer, () => graphDefinitions,
            name => name == tipGraph.name ? (TipDotGraphType?)tipGraph.Type : null,
            (add, remove) => { add?.Invoke(this); return new EntryPointerLease(remove); },
            callback => new EntryPointerLease(() => { }));
        using var actualGraph = graphManager = new NativeTip.TipDotNodeManager(new NativeTip.TipDotNodeDataRepository(), graphFactory, graphHandler, graphBindings);
        using var actualTipSystem = new NativeTip.TipDotSystem(actualGraph, graphBans, graphBindings);
        var actualTipController = new NativeTip.TipDotSystemController(actualGraph);
        player.GraphSystem = actualTipSystem;
        actualTipSystem.Initialize(); actualTipSystem.OnPlayerUpdate();
        var buttonAssets = OfflineHomeActivityEntryAssets.LoadDefault();
        var buttonTexts = JObject.Parse(buttonAssets.Texts.text)["texts"].ToDictionary(row => (string)row["key"], row => (string)row["text"]);
        using var buttonFactory = new Zjcs.Offline.HomeNativeAssets.HomeNativePrefabFactory(value => {
            value.GetComponent<ActivityEntryBtn>().Services = owner;
            foreach (var label in value.GetComponentsInChildren<TMPro.TMP_Text>(true)) if (label.font) fonts.SetupFont(label.font);
            foreach (var label in value.GetComponentsInChildren<WorldMultiLanguageText>(true))
                label.Localizer = key => buttonTexts.TryGetValue(key, out string valueText) ? valueText : text(key);
            foreach (var sound in value.GetComponentsInChildren<WorldButtonSound>(true)) sound.Post = Post;
            foreach (var item in value.GetComponentsInChildren<HomePlayerUIBase>(true)) item.PlayerServices = player;
            foreach (var linker in value.GetComponentsInChildren<TipDotNodeLinker>(true)) {
                linker.TipDotSystem = actualTipSystem; linker.Controller = actualTipController;
            }
        });
        // The original button has a zero-size root: its owning HUD layout gives
        // it the authored LayoutElement size. Supply a layout slot for this
        // isolated button-port exercise, without editing the prefab rectangle.
        var buttonSlot = new GameObject("IsolatedNativeActivityButtonSlot", typeof(RectTransform), typeof(VerticalLayoutGroup));
        buttonSlot.transform.SetParent(canvas.transform, false);
        var buttonSlotRect = (RectTransform)buttonSlot.transform;
        buttonSlotRect.anchorMin = buttonSlotRect.anchorMax = new Vector2(.5f, .5f);
        buttonSlotRect.sizeDelta = new Vector2(176, 180);
        var buttonLayout = buttonSlot.GetComponent<VerticalLayoutGroup>();
        buttonLayout.childControlWidth = buttonLayout.childControlHeight = true;
        buttonLayout.childForceExpandWidth = buttonLayout.childForceExpandHeight = false;
        var activityButton = buttonFactory.Instantiate(buttonAssets.EntryPrefab, buttonSlot.transform, false);
        activityButton.SetActive(true); yield return null;
        EntryRequire(!activityButton.activeSelf && !owner.ActivityCategories.Any(),
            "The actual original activity button hides before the selected character meets its personal conditions");
        EntryRequire(selected.ApplyInventoryTransaction("entry-native-unlock-fixture", save => {
            save.Player.Level = 10; save.Player.UnlockedMapClassIds.Add(11);
        }).IsApplied, "Persist isolated personal conditions through the real profile transaction");
        conditions.NotifyLevelUpdate(); conditions.NotifyMapDataAdd();
        yield return null;
        EntryRequire(activityButton.activeSelf && owner.ActivityCategories.SequenceEqual(new[] { HomeMenuConfigurationRules.ActivityCategoryType.Common }),
            "The same saved condition notification reveals the original button with one shared category");
        actualGraph.FlushDirtyConditionNodes();
        var buttonTip = activityButton.GetComponentsInChildren<TipDotNodeLinker>(true).Single();
        EntryRequire(originalNodes.Count == 9 && !buttonTip.IsShowTip,
            "The complete original Activity graph executes and the permanent introduction alone has no reward tip");
        Click(EntryField<Button>(activityButton.GetComponent<ActivityEntryBtn>(), "mEntryBtn"));
        var root = owner.Root; yield return EntryShown(root); yield return new WaitForSeconds(.4f);
        ActivityEntryCommonItem[] Rows() => root.GetComponentsInChildren<ActivityEntryCommonItem>(false);
        EntryRequire(Rows().Length == 1 && Rows()[0].ActivityEntryData.Type == ActivityEntryType.TopUpRebate,
            "The original native overview instantiates the permanent introduction through its real wrapper pool");
        EntryRequire(EntryField<WorldMultiLanguageText>(Rows()[0], "mMainTitleText").Text == text("activity_entry_TopUpRebate_0_mainTitle")
            && !EntryField<WorldShowRemainTimeInfo>(Rows()[0], "mDataTime").gameObject.activeSelf, "The native entry renders its original Chinese title and hides its permanent countdown node");
        Capture("rebate-entries-introduction-only-native.png");
        string saved = File.ReadAllText(profiles.GetProgressPath(slot));
        Click(EntryField<Button>(Rows()[0], "mEntryBtn")); yield return EntryShown(opened); yield return new WaitForSeconds(.3f);
        EntryRequire(opened.GetComponent<TopUpRebatePanel>() && windows.WindowCount == 2
            && opened.GetComponent<Canvas>().sortingOrder > root.GetComponent<Canvas>().sortingOrder,
            "The actual introduction entry pointer opens the complete original page above its live list");
        Capture("rebate-entries-introduction-open-native.png");
        Click(opened.GetComponentsInChildren<CloseWindowBtn>(true).Single().myButton);
        yield return new WaitUntil(() => !opened); yield return new WaitForSeconds(.3f);
        EntryRequire(File.ReadAllText(profiles.GetProgressPath(slot)) == saved && windows.WindowCount == 1,
            "Returning from the original introduction preserves the real save and list");
        var product = commerce.Catalog.Data.vouchers.OrderByDescending(value => commerce.Catalog.MoneyCost(value.moneyCostId).currencyCost).First();
        EntryRequire(commerce.Purchase(commerce.Quote("voucher", product.id, 0), CommercePaymentMethod.CashConfirmation).Code == CommerceTransactionCode.Applied,
            "Commit a real cash order while the native activity list remains open"); owner.Tick(); actualGraph.FlushDirtyConditionNodes(); yield return new WaitForSeconds(.5f);
        EntryRequire(buttonTip.IsShowTip && buttonTip.StateInfo.TipLevel == ETipDotLevelType.VeryUnImportant,
            "The real pending difference follows the original type-2 agent branch and its exact HUD priority: " + buttonTip.StateInfo.TipLevel);
        EntryRequire(Rows().Length == 2 && Rows().Select(value => value.ActivityEntryData.Type).SequenceEqual(new[] { ActivityEntryType.TopUpRebate, ActivityEntryType.PayRebate }),
            "The original native overview refills both actual ordered entries after a saved pending difference");
        var takeRow = Rows().Single(value => value.ActivityEntryData.Type == ActivityEntryType.PayRebate);
        var dots = takeRow.GetComponentsInChildren<ActivitySingerEntryRedDot>(true);
        EntryRequire(dots.Length == 3 && dots.Count(value => value.myRedDotObj.activeSelf) == 1,
            "The original three-dot mutex shows only the real take agent's red-dot object");
        player.SetVisible(false); yield return null;
        EntryRequire(dots.All(value => !value.myRedDotObj.activeSelf), "Native red dots obey the selected HUD's global visibility setting");
        EntryRequire(!EntryField<GameObject>(buttonTip, "mTipDotContent").activeSelf,
            "The actual graph system global setting also hides the native HUD tip content");
        player.SetVisible(true); yield return null; yield return null;
        Capture("rebate-entries-pending-native.png");
        Click(EntryField<Button>(takeRow, "mEntryBtn")); yield return EntryShown(opened);
        yield return new WaitUntil(() => EntryField<CanvasGroup>(opened.GetComponent<PayRebateTakePanel>(), "mCanvasGroup").alpha == 1f);
        yield return null;
        EntryRequire(opened.GetComponent<PayRebateTakePanel>() && windows.WindowCount == 2,
            "The actual take entry pointer opens the complete original take page");
        Capture("rebate-entries-take-open-native.png");
        var takeButton = EntryField<Button>(opened.GetComponent<PayRebateTakePanel>(), "mTakeButton");
        Click(takeButton);
        var confirm = canvas.GetComponentsInChildren<PayRebateConfirmTakeDialog>(true).Single(); yield return EntryShown(confirm.gameObject);
        yield return new WaitUntil(() => EntryField<WorldStateSwitcher<bool>>(confirm, "mCanTakeStateSwitcher").State);
        yield return null;
        Click(EntryField<Button>(confirm, "mConfirmBtn"));
        yield return new WaitUntil(() => canvas.GetComponentsInChildren<AwardPanel>(true).Length == 1);
        var award = canvas.GetComponentsInChildren<AwardPanel>(true).Single(); yield return EntryShown(award.gameObject);
        yield return new WaitUntil(() => EntryField<AwardContent>(award, "mAwardContent").ShowItemState == AwardContent.ShowItemStateType.ShowFinished);
        owner.Tick(); actualGraph.FlushDirtyConditionNodes(); yield return new WaitForSeconds(4f);
        EntryRequire(!availability.HasPending && owner.ActivityEntryDatas.Count == 1 && Rows().Length == 1,
            "The successful native take claim removes only its pending entry while the permanent introduction remains");
        EntryRequire(!buttonTip.IsShowTip, "The committed claim clears the original HUD aggregate tip without hiding the permanent activity button");
        Capture("rebate-entries-claim-award-native.png");
        // Use the original full-screen award close button and preserve its order.
        active = award.gameObject; popup = award.GetComponent<WorldPopupWindow>();
        var awardRoot = award.gameObject;
        Click(EntryField<Button>(award, "mCloseBtn"), new Vector2(16, 16));
        yield return new WaitUntil(() => !awardRoot && !opened);
        EntryRequire(windows.WindowCount == 1 && root, "Closing the actual committed award returns through its take owner to the same list");
        EntryRequire(commerce.Purchase(commerce.Quote("voucher", product.id, 0), CommercePaymentMethod.CashConfirmation).Code == CommerceTransactionCode.Applied,
            "Commit a later real cash difference"); owner.Tick(); actualGraph.FlushDirtyConditionNodes(); yield return new WaitForSeconds(.5f);
        EntryRequire(buttonTip.IsShowTip, "Later saved cash restores the same live original HUD aggregate tip");
        EntryRequire(Rows().Length == 2 && Rows().Single(value => value.ActivityEntryData.Type == ActivityEntryType.PayRebate) == takeRow,
            "The original per-entry pool reuses the same take widget when later cash restores it");
        Capture("rebate-entries-restored-native.png");
        Click(root.GetComponentsInChildren<CloseWindowBtn>(true).Single().myButton);
        yield return new WaitUntil(() => !owner.Root); yield return null;
        EntryRequire(buttonTip.IsShowTip && activityButton.activeInHierarchy && availability.HasPending,
            "Closing the actual list returns to its still-pending original HUD activity button");
        Capture("rebate-hud-activity-pending-native.png");
        var graphAgent = owner.ActivityEntryDatas.Single(value => value.Type == ActivityEntryType.PayRebate)
            .ActivityEntryRedDotAgents[Zjcs.Official.BagTipDots.RedDotType.RedDot];
        int AgentListeners() => EntryField<Action>(graphAgent, "OnShowUpdate")?.GetInvocationList().Length ?? 0;
        int beforeClear = AgentListeners();
        player.HasPlayer = false; actualTipSystem.OnPlayerUpdate();
        EntryRequire(beforeClear == 1 && AgentListeners() == 0,
            "Original graph release removes its subscribed agent delegate before clearing that delegate identity");
        player.HasPlayer = true; actualTipSystem.OnPlayerUpdate(); actualGraph.FlushDirtyConditionNodes(); yield return null;
        EntryRequire(AgentListeners() == 1 && buttonTip.IsShowTip,
            "The actual graph rebuild reconnects the retained native HUD selector and exactly one current agent subscription");
        owner.Dispose(); yield return new WaitUntil(() => owner.Released); yield return null;
        EntryRequire(!activityButton.activeSelf && !owner.ActivityCategories.Any(),
            "Disposing the shared entry owner immediately clears the original HUD button category");
        UnityEngine.Object.Destroy(buttonSlot); yield return null;
        EntryRequire(windows.WindowCount == 0 && actualTipSystem.OnTipDotShowChanged == null,
            "Closing the native list destroys its borrowed/pooled widgets and releases all original dot subscriptions");
        ((IDisposable)intro).Dispose(); if (takeOwner != null) ((IDisposable)takeOwner).Dispose();
        yield return new WaitUntil(() => (bool)introType.GetProperty("Released").GetValue(intro)
            && (takeOwner == null || (bool)takeType.GetProperty("Released").GetValue(takeOwner)));
        actors.Dispose(); sequences.Dispose(); commerce.CloseProfile(); UnityEngine.Object.Destroy(commerceRoot); UnityEngine.Object.Destroy(homeRoot); UnityEngine.Object.Destroy(groups); yield return null;
        HomeCurrencyWindowsNativeValidation.EntryFinished = true;
    }
}
