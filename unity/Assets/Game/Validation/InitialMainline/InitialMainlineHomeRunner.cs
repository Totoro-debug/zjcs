#if UNITY_EDITOR
using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.State;
using Zjcs.Presentation.Home;
using Zjcs.Official.ProfessionUI;
using Object = UnityEngine.Object;

// Runs the actual Home entry against a newly created, isolated character.
[InitializeOnLoad]
public static class InitialMainlineHomeValidation
{
    private const string Key = "Zjcs.InitialMainline.HomeValidation";
    static InitialMainlineHomeValidation()
    {
        EditorApplication.playModeStateChanged += state =>
        {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Key, false))
            {
                // Concurrent checkouts share source files. Keep this editor on
                // its freshly compiled inputs for the duration of the play run.
                LockRefresh();
                new GameObject("Initial mainline Home fixture").AddComponent<InitialMainlineHomeRunner>();
            }
        };
        EditorApplication.update += () =>
        {
            if (SessionState.GetBool(Key, false)
                && EditorApplication.timeSinceStartup > SessionState.GetFloat(Key + ".deadline", float.MaxValue))
                Finish(new TimeoutException("Initial mainline Home validation timed out."));
        };
    }

    public static void Run()
    {
        string work = Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR")
            ?? throw new InvalidOperationException("Owned validation workspace required."));
        if (!File.Exists(Path.Combine(work, ".zjcs-validation.json")))
            throw new InvalidOperationException("Owned validation workspace required.");
        if (Environment.GetEnvironmentVariable("ZJCS_INITIAL_MAINLAND_IMPORT") == "1")
            Type.GetType("Zjcs.Editor.MainlandUI.MainlandNativeAssetValidation, Zjcs.Editor.MainlandUI", true)
                .GetMethod("Validate", BindingFlags.Public | BindingFlags.Static).Invoke(null, null);
        LockRefresh();
        Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION", "1");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        // Reuse the formal Home fixture's frame setup, including its non-batch
        // restriction and non-focusing Game View creation.
        Type.GetType("HomeNativePlayerValidation, Zjcs.HomeNativePlayerValidation", true)
            .GetMethod("ConfigureNativeFrame", BindingFlags.Static | BindingFlags.NonPublic).Invoke(null, null);
        SessionState.SetFloat(Key + ".deadline", (float)EditorApplication.timeSinceStartup + 900);
        SessionState.SetBool(Key, true);
        EditorApplication.EnterPlaymode();
    }

    public static void InspectWeaponSprites()
    {
        try
        {
            var type = Type.GetType("Zjcs.Offline.HomeUI.HomeStoryOptionAssets, Zjcs.Offline.HomeUI", true);
            var assets = type.GetMethod("LoadDefault").Invoke(null, null);
            var sprites = (TMPro.TMP_SpriteAsset)type.GetField("Profession").GetValue(assets);
            if (!sprites || !sprites.material || !sprites.spriteSheet)
                throw new InvalidOperationException("The original Profession sprite asset closure did not import.");
            Debug.Log("INITIAL_WEAPON_SPRITE_ASSET " + sprites.name + ":" + sprites.hashCode
                + ":" + TMPro.TMP_TextUtilities.GetSimpleHashCode(sprites.name)
                + ":" + sprites.spriteCharacterTable.Count + ":" + sprites.spriteGlyphTable.Count);
            var canvas = new GameObject("Original option sprite inspection", typeof(Canvas));
            var text = new GameObject("Original option label", typeof(RectTransform), typeof(TMPro.TextMeshProUGUI))
                .GetComponent<TMPro.TextMeshProUGUI>();
            text.transform.SetParent(canvas.transform, false);
            text.font = TMPro.TMP_Settings.defaultFontAsset;
            text.text = "<sprite=\"Profession\" index=10>";
            text.ForceMeshUpdate(true, true);
            int count = text.textInfo.characterInfo.Take(text.textInfo.characterCount)
                .Count(character => character.elementType == TMPro.TMP_TextElementType.Sprite);
            Debug.Log("INITIAL_WEAPON_SPRITE_MESH " + count + ":" + text.GetParsedText());
            if (count != 1) throw new InvalidOperationException("Original Profession sprite tag did not resolve.");
            Object.DestroyImmediate(canvas);
            EditorApplication.Exit(0);
        }
        catch (Exception error) { Debug.LogException(error); EditorApplication.Exit(1); }
    }

    private static void LockRefresh()
    {
        if (SessionState.GetBool(Key + ".refreshLocked", false)) return;
        AssetDatabase.DisallowAutoRefresh();
        SessionState.SetBool(Key + ".refreshLocked", true);
    }

    internal static void Finish(Exception error)
    {
        SessionState.SetBool(Key, false);
        if (SessionState.GetBool(Key + ".refreshLocked", false))
        {
            SessionState.SetBool(Key + ".refreshLocked", false);
            AssetDatabase.AllowAutoRefresh();
        }
        if (error == null) Debug.Log("INITIAL_MAINLINE_HOME_PASSED: actual Home UI and requested original mainline stage, isolated saves and process-local native input.");
        else Debug.LogException(error);
        EditorApplication.Exit(error == null ? 0 : 1);
    }
}

public sealed partial class InitialMainlineHomeRunner : MonoBehaviour
{
    private HomeFeatureRuntime home;
    private int errors;
    private string work;
    private NativePointer scenePointer;
    private bool initialMapHandoff;
    private bool externallyOwned;
    private IEnumerator Start()
    {
        if (externallyOwned) yield break;
        Application.runInBackground = true;
        AudioListener.volume = 0;
        Application.logMessageReceived += Observe;
        var steps = new Stack<IEnumerator>();
        steps.Push(Check());
        Exception failure = null;
        while (steps.Count > 0)
        {
            object current;
            try
            {
                if (!steps.Peek().MoveNext()) { steps.Pop(); continue; }
                current = steps.Peek().Current;
                if (current is IEnumerator nested) { steps.Push(nested); continue; }
            }
            catch (Exception error) { failure = error; break; }
            yield return current;
        }
        if (failure != null)
        {
            Debug.LogException(failure);
            yield return Capture("initial-mainline-failure.png");
        }
        try { home?.Close(); }
        catch (Exception cleanup) { if (failure == null) failure = cleanup; else Debug.LogException(cleanup); }
        Application.logMessageReceived -= Observe;
        InitialMainlineHomeValidation.Finish(failure ?? (errors == 0 ? null
            : new InvalidOperationException("Unexpected Home errors: " + errors)));
    }

    private void Observe(string message, string stack, LogType type)
    {
        if (type == LogType.Exception || type == LogType.Error || type == LogType.Assert) errors++;
    }

    private IEnumerator Check()
    {
        work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        if (Environment.GetEnvironmentVariable("ZJCS_INITIAL_PLAYER_LIFETIME") == "1") { yield return CheckSharedPlayerLifetime(); yield break; }
        string resume = Environment.GetEnvironmentVariable("ZJCS_INITIAL_MAINLAND_RESUME");
        if (!string.IsNullOrEmpty(resume)) { yield return CheckResumedMainland(resume); yield break; }
        string saves = Path.Combine(work, "first-story-saves-" + Guid.NewGuid().ToString("N"));
        var creation = CharacterCreationOfflineService.OpenDefault(saves);
        string slot = creation.CreateSlot();
        var draft = creation.OpenDraft(slot);
        draft.name = "初始剧情测试";
        Require(creation.TryCreateCharacter(slot, draft, out string error), error);
        var born = Zjcs.Offline.Progression.OfflineMainlineProgressSession.OpenCharacter(new ProfileSlotCatalog(saves), slot);
        var initialMap = born.Save.World.Maps.Single(value => value.MapClassId == 10);
        Require(initialMap.Regions.Select(value => value.Region).OrderBy(value => value).SequenceEqual(new[] { 0, 1, 2, 3, 4 })
            && initialMap.Regions.All(value => value.Progress == 0), "The confirmed creation transaction persists all five initial-island zero regions.");
        Require(born.Save.World.ActivatedGoddessRegions.Count == 0 && born.Save.Player.UnlockedMapClassIds.Count == 0,
            "The creation bootstrap does not grant a goddess activation or later-map unlock.");
        string beforeFailure = JsonUtility.ToJson(born.Save);
        var rejected = born.ApplyCharacterInitialization(player => {
            player.CharacterName = "回滚验证";
            throw new InvalidOperationException("Injected isolated creation failure");
        }, 11, new[] { 0 }, "initial-home-validation:atomic-creation-failure");
        Require(rejected.Status == Zjcs.Offline.Progression.ProgressionResultStatus.InvalidState
            && JsonUtility.ToJson(born.Save) == beforeFailure
            && JsonUtility.ToJson(Zjcs.Offline.Progression.OfflineMainlineProgressSession.OpenCharacter(new ProfileSlotCatalog(saves), slot).Save) == beforeFailure,
            "A failed character/map initialization leaves memory and the durable profile unchanged.");
        bool popupProbe = Environment.GetEnvironmentVariable("ZJCS_INITIAL_MAINLINE_POPUP_FIXTURE") == "1";
        bool skillProbe = Environment.GetEnvironmentVariable("ZJCS_INITIAL_SKILL_GUIDE") == "1";
        if (popupProbe || skillProbe) Require(creation.TrySetInitialWeapon(slot, 200, out error), error);
        scenePointer = new NativePointer();
        home = HomeFeatureRuntime.BeginWithNativePointer(slot, saves, null, scenePointer, onOpenMainland: () => initialMapHandoff = true);
        yield return CheckCreatedHome(slot, saves, popupProbe, skillProbe);
    }

    private IEnumerator CheckCreatedHome(string slot, string saves, bool popupProbe, bool skillProbe)
    {
        Require(!home.Hud.CharacterPageOpen && (int)typeof(HomeHudView)
            .GetField("selectedTab", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(home.Hud) == 2,
            "A newly created character enters the Home scene with the Home tab selected; the character page is initially closed.");
        Require(home.Rules.IsMet(new Zjcs.Offline.Home.HomeConditionNode { _type = "MapWorldActivedCondition", MapClassId = 10 }, home.Rules.CurrentContext)
            && !home.Rules.IsMet(new Zjcs.Offline.Home.HomeConditionNode { _type = "MapWorldActivedCondition", MapClassId = 11 }, home.Rules.CurrentContext),
            "Shared world activation conditions read actual map records instead of succeeding unconditionally.");
        Require(home.Profile.Save.Player.Level == 1 && home.Profile.Save.Player.SubRank == 1,
            "New characters retain the original PlayerData level and subrank defaults.");
        Require(home.Profile.Save.Player.Inventory.Single(value => value.ItemId == 57).Count == 0,
            "A new character has no invented stamina grant.");
        if (!Object.FindObjectOfType<AudioListener>()) home.Scene.Camera.gameObject.AddComponent<AudioListener>();
        if (skillProbe)
        {
            home.enabled = false;
            yield return CheckStandaloneSkillGuide();
            yield break;
        }
        if (Environment.GetEnvironmentVariable("ZJCS_INITIAL_EQUIPMENT_WEAR") == "1")
        {
            home.enabled = false;
            yield return CheckStandaloneEquipmentWear();
            yield break;
        }
        if (Environment.GetEnvironmentVariable("ZJCS_NATIVE_EQUIPMENT_LIST") == "1")
        {
            home.enabled = false;
            yield return CheckNativeEquipmentList();
            if (Environment.GetEnvironmentVariable("ZJCS_EQUIPMENT_ICON_SERVICES") == "1")
                yield return CheckEquipmentIconServices();
            yield break;
        }
        var actor = home.HomePlayerTransform;
        Require(actor && actor.IsChildOf(home.Scene.Root.transform), "Formal Home owns its initial player.");
        var runner = (HomeTutorialRunner)typeof(HomeFeatureRuntime)
            .GetField("initialTutorialRunner", BindingFlags.NonPublic | BindingFlags.Instance).GetValue(home);
        Require(popupProbe || runner != null, "Unchosen character starts original initial mainline.");
        if (popupProbe)
        {
            // Isolate the popup contract while keeping real profile creation,
            // official icon selection, Home construction and pointer dispatch.
            home.enabled = false;
            yield return CheckStandaloneCharacterPopup(runner);
            yield break;
        }
        float deadline = Time.realtimeSinceStartup + 120;
        bool dialogueCaptured = false, transitionCaptured = false;
        float nextClick = 0;
        int lastNode = -1;
        while (!runner.IsGuideCompleted("FirstStory") && Time.realtimeSinceStartup < deadline)
        {
            Require(!runner.IsBlocked, runner.LastError);
            if (lastNode != runner.ActiveNodeId)
            {
                lastNode = runner.ActiveNodeId;
                Debug.Log("FIRST_STORY_HOME_NODE " + runner.ActiveGuideName + ":" + lastNode);
            }
            Require(home.HomePlayerTransform == actor, "FirstStory retains the formal Home player.");
            if (runner.ActiveGuideName == "FirstStory" && runner.ActiveNodeId == 23)
            {
                var next = home.Hud.CanvasTransform.GetComponentsInChildren<Button>()
                    .FirstOrDefault(button => button.name == "NextBtn" && button.isActiveAndEnabled && button.interactable);
                if (next)
                {
                    if (!dialogueCaptured)
                    {
                        yield return new WaitForSeconds(.6f);
                        yield return Capture("first-story-home-dialogue.png");
                        dialogueCaptured = true;
                    }
                    if (Time.realtimeSinceStartup >= nextClick)
                    {
                        Click(next);
                        nextClick = Time.realtimeSinceStartup + .35f;
                    }
                }
            }
            if (!transitionCaptured && runner.ActiveGuideName == "FirstStory" && runner.ActiveNodeId == 31)
            {
                yield return new WaitForSeconds(.8f);
                yield return Capture("first-story-home-transition.png");
                transitionCaptured = true;
            }
            yield return null;
        }
        Require(runner.IsGuideCompleted("FirstStory"), "FirstStory completes through native input: " + runner.LastError);
        Require(dialogueCaptured && transitionCaptured, "Native dialogue and transition actually rendered.");
        Require(home.HomePlayerTransform == actor, "The same player remains after the initial reveal.");
        Vector3 viewport = home.Scene.Camera.WorldToViewportPoint(actor.position);
        Require(viewport.x > 0 && viewport.x < 1 && viewport.y > 0 && viewport.y < 1,
            "Original initial camera actually reveals the prone player: " + viewport);
        if (Environment.GetEnvironmentVariable("ZJCS_INITIAL_MAINLINE_REPAIR") == "1")
            yield return CheckRepair(runner, actor);
        int expectedWeapon = 0;
        if (int.TryParse(Environment.GetEnvironmentVariable("ZJCS_INITIAL_MAINLINE_WEAPON"), out int selectedWeapon))
        {
            Require(selectedWeapon == 200 || selectedWeapon == 201, "Select one of the two original weapon branches.");
            Require(runner.IsGuideCompleted("RepaireFurniture2"), "The weapon test follows the actual original repair guide.");
            expectedWeapon = selectedWeapon;
            yield return CheckInitialWeapon(runner, actor, expectedWeapon);
        }
        if (Environment.GetEnvironmentVariable("ZJCS_INITIAL_PREPARATION_CHAIN") == "1")
            yield return CheckPreparationChain(runner);
        if (Environment.GetEnvironmentVariable("ZJCS_INITIAL_MAINLAND_ENTRY") == "1")
            yield return CheckMainlandEntry(runner);
        if (Environment.GetEnvironmentVariable("ZJCS_INITIAL_MAINLINE_CHARACTER") == "1")
            yield return CheckCharacterEntry(runner);
        // Suspend before the next story starts; no later unsupported node is skipped.
        home.enabled = false;
        yield return Capture("first-story-home-revealed.png");
        Require(runner.LocalStoryCount("FirstStory") == 1 && runner.LocalStoryState("FirstStory") == 2,
            "Original FirstStory count/state complete once.");
        Require(home.Profile.Save.Player.Wardrobe.Profession == 0 && home.Profile.Save.Player.InitialWeaponType == expectedWeapon,
            "The source dialogue selects only its weapon and retains the original unpromoted profession.");
        object furnitureResources = NativeFurnitureResources(home);
        home.Close(); home = null;
        // Deferred native instance/resource releases must finish before success.
        for (int frame = 0; frame < 10; frame++) yield return null;
        RequireFurnitureResourcesReleased(furnitureResources);
        var reloaded = new HomeTutorialRunner(Zjcs.Offline.Home.HomeTutorialCatalog.LoadInitialMainline(),
            new CompletedHost(), Path.Combine(new ProfileSlotCatalog(saves).GetSlotDirectory(slot), "initial-mainline.json"));
        if (Environment.GetEnvironmentVariable("ZJCS_INITIAL_MAINLAND_ENTRY") == "1")
            Require(reloaded.IsGuideCompleted("FirstEnterMap") && reloaded.LocalStoryCount("FirstEnterMap") == 1,
                "The actual mainland entry completes once and survives cold reopen.");
        Require(reloaded.IsGuideCompleted("FirstStory") && reloaded.LocalStoryCount("FirstStory") == 1,
            "FirstStory completion survives an actual disk reopen.");
        if (Environment.GetEnvironmentVariable("ZJCS_INITIAL_MAINLINE_REPAIR") == "1")
            Require(reloaded.IsGuideCompleted("RepaireFurniture2") && reloaded.LocalStoryCount("RepaireFurniture2") == 1,
                "Original Home repair story completion survives an actual disk reopen.");
        if (expectedWeapon != 0)
        {
            Require(reloaded.IsGuideCompleted("InitialWeapon") && reloaded.LocalStoryCount("InitialWeapon") == 1,
                "Original weapon story completes once and survives an actual disk reopen.");
            var reopened = Zjcs.Offline.Progression.OfflineMainlineProgressSession.OpenCharacter(new ProfileSlotCatalog(saves), slot);
            Require(reopened.Save.Player.InitialWeaponType == expectedWeapon, "The selected original weapon survives an actual profile reopen.");
            if (Environment.GetEnvironmentVariable("ZJCS_INITIAL_PREPARATION_CHAIN") == "1")
            {
                foreach (string story in new[] { "FirstWearEquip", "FirstEquipSkill" })
                    Require(reloaded.IsGuideCompleted(story) && reloaded.LocalStoryCount(story) == 1,
                        "The actual preparation story completes once and survives disk reopen: " + story);
                var equipped = reopened.Save.Player.Equipment.Equipped.Single(value => value.Position == 10);
                Require(reopened.Save.Player.Equipment.Instances.Single(value => value.InstanceId == equipped.InstanceId).ItemId
                    == (expectedWeapon == 200 ? 20000 : 20500), "The actual selected weapon remains equipped after closing Home.");
                Require(reopened.Save.Player.Skills.Plans[0].ActiveSkills.Contains(expectedWeapon == 200 ? 10008 : 10000),
                    "The actual selected skill remains installed after closing Home.");
            }
        }
    }

    private static object NativeFurnitureResources(HomeFeatureRuntime runtime)
    {
        const BindingFlags flags = BindingFlags.Instance | BindingFlags.NonPublic;
        object owner = typeof(HomeFeatureRuntime).GetField("storage", flags).GetValue(runtime);
        return owner.GetType().GetField("textures", flags).GetValue(owner);
    }

    private static void RequireFurnitureResourcesReleased(object owner)
    {
        var type = owner.GetType();
        Require((bool)type.GetField("disposed", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(owner)
            && (int)type.GetProperty("OpenAssetHandles").GetValue(owner) == 0
            && (int)type.GetProperty("OpenTextureHandles").GetValue(owner) == 0,
            "Home releases its native furniture catalog after every real asset/texture handle returns, including the replacement-page portrait capture.");
        Debug.Log("INITIAL_FURNITURE_RELEASE_PASSED: all native asset/texture handles returned and the resource catalog disposed.");
    }

    public static object CreateNativePointer() => new NativePointer();

    // Integration seam for the real creation controller. The same Home checks
    // run on its live instance; only its final callback is intercepted at the
    // explicitly excluded island-map boundary.
    public static IEnumerator ContinueCreatedHome(object runtime, object pointer, string slot, string saves, string output, int weapon)
    {
        var validator = new GameObject("Created Home validation").AddComponent<InitialMainlineHomeRunner>();
        validator.externallyOwned = true;
        validator.home = (HomeFeatureRuntime)runtime;
        validator.scenePointer = (NativePointer)pointer;
        validator.work = Path.GetFullPath(output);
        Require(File.Exists(Path.Combine(validator.work, ".zjcs-validation.json")), "Owned validation output is required.");
        var callbackField = typeof(HomeFeatureRuntime).GetField("onOpenMainland", BindingFlags.Instance | BindingFlags.NonPublic);
        var original = (Action)callbackField.GetValue(validator.home);
        Require(original != null && original.Method.Name == "OpenInitialIslandFromHome", "The real creation controller owns the island handoff.");
        callbackField.SetValue(validator.home, (Action)(() => validator.initialMapHandoff = true));
        string[] names = { "ZJCS_INITIAL_MAINLINE_REPAIR", "ZJCS_INITIAL_MAINLINE_WEAPON", "ZJCS_INITIAL_PREPARATION_CHAIN", "ZJCS_INITIAL_MAINLAND_ENTRY" };
        string[] previous = names.Select(Environment.GetEnvironmentVariable).ToArray();
        string[] requested = { "1", weapon.ToString(System.Globalization.CultureInfo.InvariantCulture), "1", "1" };
        for (int index = 0; index < names.Length; index++) Environment.SetEnvironmentVariable(names[index], requested[index]);
        try { yield return validator.CheckCreatedHome(slot, saves, false, false); }
        finally
        {
            for (int index = 0; index < names.Length; index++) Environment.SetEnvironmentVariable(names[index], previous[index]);
            if (validator.home) callbackField.SetValue(validator.home, original);
            Object.Destroy(validator.gameObject);
        }
    }

    [Serializable] private sealed class RepairFields { public int Furniture; public string StoryUIKey; public WindowFields WindowPrefab; }
    [Serializable] private sealed class WindowFields { public string mWindowPath; }
    private IEnumerator CheckRepair(HomeTutorialRunner runner, Transform player)
    {
        var catalog = Zjcs.Offline.Home.HomeTutorialCatalog.LoadInitialMainline();
        var guide = catalog.Guides.Single(value => value.name == "RepaireFurniture2");
        float deadline = Time.realtimeSinceStartup + 360;
        float nextInput = 0;
        string lastNode = null;
        bool npcCaptured = false, insideNpcCaptured = false;
        var clickedGuidedButtons = new HashSet<string>();
        var capturedWindows = new HashSet<int>();
        while (!runner.IsGuideCompleted(guide.name) && Time.realtimeSinceStartup < deadline)
        {
            Require(!runner.IsBlocked, runner.LastError);
            Require(home.HomePlayerTransform == player, "The original repair story keeps the same player.");
            string current = runner.ActiveGuideName + ":" + runner.ActiveNodeId;
            var node = guide.nodes.FirstOrDefault(value => value.id == runner.ActiveNodeId);
            if (current != lastNode)
            {
                lastNode = current;
                deadline = Time.realtimeSinceStartup + 120;
                Debug.Log("INITIAL_REPAIR_HOME_NODE " + current + ":" + node?.type);
            }
            if (!npcCaptured && home.HomeNpcTransform && node?.type == "DialogNode")
            {
                yield return new WaitForSeconds(.6f);
                yield return Capture("initial-repair-home-npc.png");
                Require(Mathf.Abs(Mathf.Abs(home.HomeNpcTransform.localScale.x) - .4f) < .0001f,
                    "The actual original Home NPC scale is retained in the formal scene.");
                npcCaptured = true;
            }
            if (!insideNpcCaptured && runner.ActiveNodeId == 93 && node?.type == "DialogNode")
            {
                yield return new WaitForSeconds(.6f);
                Require(home.HomeNpcTransform && Vector3.Distance(home.HomeNpcTransform.localPosition,
                    new Vector3(12.31f, -5.11f, 0)) < .001f, "The original NPC leaves and reappears at the authored indoor point.");
                yield return Capture("initial-repair-home-npc-inside.png");
                insideNpcCaptured = true;
            }
            if (Time.realtimeSinceStartup >= nextInput)
            {
                var controls = home.Hud.CanvasTransform.GetComponentsInChildren<Button>();
                var next = controls.FirstOrDefault(value => value.name == "NextBtn" && value.isActiveAndEnabled && value.interactable);
                var option = home.Hud.CanvasTransform.GetComponentsInChildren<MonoBehaviour>()
                    .FirstOrDefault(value => value && value.isActiveAndEnabled && value.GetType().Name == "OptionTalkDialogItem");
                var repaired = Object.FindObjectOfType<Zjcs.Official.HomeUI.FurnitureRepairedNotifyDialog>();
                if (option) ClickObject(option.gameObject);
                else if (next) Click(next);
                else if (repaired && repaired.gameObject.activeInHierarchy)
                {
                    if (capturedWindows.Add(-node.id))
                        yield return Capture("initial-repair-notify-" + node.id + ".png");
                    var close = repaired.GetComponentInChildren<CloseWindowBtn>();
                    if (close) ClickObject(close.gameObject, true, waitForHit: true);
                }
                else if (node?.type == "WaitAllNoTipWindowClosedNode" && home.Hud.AnyModalOpen)
                {
                    yield return Capture("initial-repair-close-window-" + runner.ActiveNodeId + ".png");
                    var close = controls.FirstOrDefault(value => value.name == "CloseObj" && value.isActiveAndEnabled && value.interactable);
                    if (close) ClickObject(close.gameObject, true);
                    else ClickWindowBackdrop();
                }
                else if (node?.type == "MaskHeapCartItemUnlockButtonNode")
                {
                    var unlock = home.Hud.FindTutorialUnlockButton();
                    if (unlock && unlock.isActiveAndEnabled && unlock.interactable)
                    {
                        yield return Capture("initial-repair-cart-unlock.png");
                        Click(unlock);
                    }
                }
                else if (node?.type == "ClickBtnNode")
                {
                    string key = JsonUtility.FromJson<RepairFields>(node.payload).StoryUIKey;
                    var target = home.NativeStorageStoryNodes.GetNode(key);
                    var button = target ? target.GetComponent<Button>() : null;
                    if (button && button.isActiveAndEnabled && button.interactable && !clickedGuidedButtons.Contains(current))
                    {
                        yield return Capture("initial-repair-guided-button-" + runner.ActiveNodeId + ".png");
                        Click(button);
                        clickedGuidedButtons.Add(current);
                    }
                }
                else if (node?.type == "RepairFurnitureNode" || node?.type == "WaitWindowOpenedNode")
                {
                    if (node.type == "WaitWindowOpenedNode" && capturedWindows.Add(node.id))
                    {
                        yield return Capture("initial-repair-window-" + node.id + ".png");
                        Debug.Log("INITIAL_REPAIR_WINDOW_STATE " + node.id + ":modal=" + home.Hud.AnyModalOpen
                            + ":windows=" + string.Join(",", home.Hud.CanvasTransform.GetComponentsInChildren<Transform>(true)
                                .Where(value => value.name.Contains("Bag") || value.name.Contains("Storage"))
                                .Select(value => value.name + "=" + value.gameObject.activeInHierarchy)));
                    }
                    var repair = Object.FindObjectOfType<Zjcs.Official.HomeUI.FurnitureRepairDialog>()?.RepairBtn;
                    if (repair && repair.gameObject.activeInHierarchy)
                    {
                        yield return Capture("initial-repair-home-button-" + runner.ActiveNodeId + ".png");
                        Require(!home.Hud.CanvasTransform.GetComponentsInChildren<TMPro.TMP_Text>()
                            .Any(label => label.text.Contains("story_tip_")),
                            "Original furniture repair hints render their official localized text.");
                        ClickObject(repair.gameObject, waitForHit: true);
                    }
                    else if (!home.Hud.AnyModalOpen)
                    {
                        var fields = JsonUtility.FromJson<RepairFields>(node.payload);
                        int furniture = node.type == "RepairFurnitureNode" ? fields.Furniture
                            : fields.WindowPrefab?.mWindowPath == "Furniture/FurnitureCartDialog" ? 10
                            : fields.WindowPrefab?.mWindowPath == "PlayerBagPanel/PlayerBagPanel" ? 7
                            : throw new InvalidOperationException("Bind the original scene window target: " + fields.WindowPrefab?.mWindowPath);
                        Require(home.Scene.TryGetFurnitureClickBounds(furniture, out Rect bounds), "Original furniture has native click bounds: " + furniture);
                        Vector2 point = home.Scene.Camera.WorldToScreenPoint(bounds.center);
                        scenePointer.Press(point); yield return null;
                        scenePointer.Release(point); yield return null;
                        scenePointer.Clear();
                    }
                }
                nextInput = Time.realtimeSinceStartup + .35f;
            }
            yield return null;
        }
        if (!runner.IsGuideCompleted(guide.name))
        {
            yield return Capture("initial-repair-pending.png");
            Debug.Log("INITIAL_REPAIR_PENDING modal=" + home.Hud.AnyModalOpen + ":windows="
                + string.Join(",", home.Hud.CanvasTransform.GetComponentsInChildren<Zjcs.Official.WorldUI.WorldPopupWindow>()
                    .Select(value => value.name)));
        }
        Require(runner.IsGuideCompleted(guide.name), "Original repair story completes through native input: " + lastNode + ":" + runner.LastError);
        Require(npcCaptured, "The actual Home NPC and repair dialogue render in the formal Home.");
        Require(insideNpcCaptured, "Original NPC indoor reappearance actually renders.");
        Require(home.HasFurnitureForSkin(10) && home.HasFurnitureForSkin(7), "The source guide completes with the actual cart and storage ownership.");
        yield return Capture("initial-repair-home-complete.png");
    }

    private IEnumerator CheckInitialWeapon(HomeTutorialRunner runner, Transform player, int weapon)
    {
        var guide = Zjcs.Offline.Home.HomeTutorialCatalog.LoadInitialMainline().Guides.Single(value => value.name == "InitialWeapon");
        float deadline = Time.realtimeSinceStartup + 180, nextInput = 0;
        string lastNode = null;
        bool optionsCaptured = false;
        while (!runner.IsGuideCompleted(guide.name) && Time.realtimeSinceStartup < deadline)
        {
            Require(!runner.IsBlocked, runner.LastError);
            Require(home.HomePlayerTransform == player, "The original weapon story keeps the same formal Home actor.");
            string current = runner.ActiveGuideName + ":" + runner.ActiveNodeId;
            var node = guide.nodes.FirstOrDefault(value => value.id == runner.ActiveNodeId);
            if (lastNode != current) { lastNode = current; Debug.Log("INITIAL_WEAPON_HOME_NODE " + current + ":" + node?.type); }
            if (Time.realtimeSinceStartup >= nextInput)
            {
                var controls = home.Hud.CanvasTransform.GetComponentsInChildren<Button>();
                var options = home.Hud.CanvasTransform.GetComponentsInChildren<MonoBehaviour>()
                    .Where(value => value && value.isActiveAndEnabled && value.GetType().Name == "OptionTalkDialogItem").ToArray();
                var next = controls.FirstOrDefault(value => value.name == "NextBtn" && value.isActiveAndEnabled && value.interactable);
                if (options.Length > 0)
                {
                    Require(options.Length == 2, "Original initial weapon dialogue exposes its two authored choices.");
                    yield return Capture("initial-weapon-options-" + weapon + ".png");
                    foreach (var choice in options)
                    {
                        var labels = choice.GetComponentsInChildren<TMPro.TMP_Text>();
                        foreach (var label in labels)
                        {
                            label.ForceMeshUpdate();
                            Require(!label.GetParsedText().Contains("_option_minir"), "Missing source option subtitles stay hidden.");
                        }
                        Require(labels.Any(label => label.textInfo.characterInfo.Take(label.textInfo.characterCount)
                            .Count(character => character.elementType == TMPro.TMP_TextElementType.Sprite) == 1),
                            "Each original weapon choice renders its authored inline Profession sprite: "
                            + string.Join("; ", labels.Select(label => label.name + ":" + label.text + ":" + label.textInfo.spriteCount)));
                    }
                    var option = options.Single(value => (int)value.GetType().GetField("mIndex", BindingFlags.NonPublic | BindingFlags.Instance)
                        .GetValue(value) == (weapon == 201 ? 0 : 1));
                    yield return Capture("initial-weapon-options-" + weapon + ".png");
                    ClickObject(option.gameObject);
                    optionsCaptured = true;
                }
                else if (next) Click(next);
                else if (node?.type == "WaitAllNoTipWindowClosedNode" && home.Hud.AnyModalOpen)
                {
                    var close = controls.FirstOrDefault(value => value.name == "CloseObj" && value.isActiveAndEnabled && value.interactable);
                    if (close)
                    {
                        var icons = home.Hud.CanvasTransform.GetComponentsInChildren<ItemIcon>()
                            .Where(value => value.myInfo != null && (value.myInfo.ClassId == (weapon == 201 ? 20500 : 20000)
                                || value.myInfo.ClassId == (weapon == 201 ? 10000 : 10008))).ToArray();
                        Require(icons.Length == 1, "The actual original award panel presents its selected reward icon.");
                        var icon = icons[0];
                        var images = Resources.Load<Zjcs.Offline.ProfessionUI.OfflineProfessionImageCatalog>("Home/InitialMainlineRewardImages");
                        var expected = images.Entries.Single(value => value.Path == "Assets/Image/" + icon.myInfo.Icon);
                        yield return Capture("initial-weapon-award-" + weapon + "-" + runner.ActiveNodeId + ".png");
                        Require(icon.IconSprite && icon.IconGameObject.activeInHierarchy && icon.IconSprite == expected.Asset,
                            "The reward icon resolves the original item-table Sprite: " + icon.myInfo.ClassId
                            + ":" + icon.IconSprite + ":expected=" + expected.Asset);
                        ClickObject(close.gameObject, true);
                    }
                    else ClickWindowBackdrop();
                }
                nextInput = Time.realtimeSinceStartup + .35f;
            }
            yield return null;
        }
        Require(runner.IsGuideCompleted(guide.name), "The original weapon story completes through native input: " + lastNode + ":" + runner.LastError);
        Require(optionsCaptured, "The actual original weapon options rendered and received simulated pointer input.");
        int equipment = weapon == 201 ? 20500 : 20000, skill = weapon == 201 ? 10000 : 10008;
        Require(home.Profile.Save.Player.InitialWeaponType == weapon, "The source option selects its authored weapon type.");
        Require(home.Profile.Save.Player.Equipment.Instances.Count(value => value.ItemId == equipment) == 1,
            "The original fixed award grants exactly one correct initial weapon instance.");
        Require(home.Profile.Save.Player.Skills.Skills.Count(value => value.ClassId == skill && value.Rank == 1) == 1,
            "The original fixed award grants the selected branch's rank-one skill exactly once.");
        yield return Capture("initial-weapon-complete-" + weapon + ".png");
    }

    private IEnumerator CheckCharacterEntry(HomeTutorialRunner runner)
    {
        float deadline = Time.realtimeSinceStartup + 120, nextInput = 0;
        bool clicked = false;
        while (Time.realtimeSinceStartup < deadline)
        {
            Require(!runner.IsBlocked, runner.LastError);
            if (runner.ActiveGuideName == "FirstWearEquip" && runner.ActiveNodeId == 8) break;
            if (runner.ActiveGuideName == "FirstWearEquip" && runner.ActiveNodeId == 7
                && Time.realtimeSinceStartup >= nextInput)
            {
                var tab = home.NativeStorageStoryNodes.GetNode("PublicBottomBar.CharacterTabItem");
                Require(tab && tab.activeInHierarchy, "The original serialized character-tab registration is active.");
                clicked |= ClickObject(tab, waitForHit: true);
                nextInput = Time.realtimeSinceStartup + .35f;
            }
            yield return null;
        }
        Require(clicked && runner.ActiveGuideName == "FirstWearEquip" && runner.ActiveNodeId == 8,
            "The original guide opens the actual character page through the registered tab: " + runner.ActiveGuideName + ":" + runner.ActiveNodeId);
        foreach (string key in new[] { "CharacterPanel", "CharacterPanel.WeaponBtn", "CharacterPanel.SkillBtn" })
        {
            var target = home.NativeStorageStoryNodes.GetNode(key);
            Require(target && target.activeInHierarchy, "The current original character story target is registered: " + key);
        }
        // The saved node changes before its host is entered on the next tick.
        // Allow the original mask/transition to render before visual inspection.
        yield return new WaitForSeconds(.5f);
        yield return Capture("initial-mainline-character-weapon-guide.png");
        if (Environment.GetEnvironmentVariable("ZJCS_INITIAL_MAINLINE_POPUP_GATE") == "1")
            yield return CheckCharacterPopupGate(runner);
        Debug.Log("INITIAL_MAINLINE_CHARACTER_READY: source character-tab pointer input and original character/weapon/skill registrations.");
    }

    private IEnumerator CheckStandaloneCharacterPopup(HomeTutorialRunner runner)
    {
        var tab = home.NativeStorageStoryNodes.GetNode("PublicBottomBar.CharacterTabItem");
        bool clicked = false;
        float deadline = Time.realtimeSinceStartup + 30;
        while (!clicked && Time.realtimeSinceStartup < deadline)
        {
            clicked = ClickObject(tab, waitForHit: true);
            yield return null;
        }
        Require(clicked && home.Hud.CharacterPageOpen, "The real bottom tab opens the character panel.");
        var slots = Object.FindObjectOfType<Zjcs.Presentation.Character.CharacterEquipSlots>();
        yield return new WaitForEndOfFrame();
        var character = home.NativeStorageStoryNodes.GetNode("CharacterPanel");
        var empties = character.GetComponentsInChildren<ItemIcon>(true).Where(value => value.GetType().Name == "ItemIconEmpty").ToArray();
        Require(empties.Length == 5 && empties.All(value => value.Button && !value.Button.enabled),
            "All five empty equipment slots retain the official prefab and disabled icon-button state: "
            + empties.Length + ":" + string.Join(",", empties.Select(value => value.transform.parent.name + "=" + (value.Button ? value.Button.enabled.ToString() : "no-button"))));
        yield return new WaitForSeconds(.3f);
        yield return Capture("initial-character-native-empty-slots.png");
        yield return CheckCharacterPopupGate(runner);
        Debug.Log("INITIAL_MAINLINE_POPUP_FIXTURE_PASSED: actual native empty slots and source popup contract.");
    }

    private bool OriginalNoTipCondition()
    {
        var guide = Zjcs.Offline.Home.HomeTutorialCatalog.LoadInitialMainline().Guide("FirstEquipSkill");
        var node = guide.nodes.Single(value => value.type == "AllNoTipWinClosedConditionNode");
        object[] arguments = { guide, node, false, null };
        bool supported = (bool)typeof(HomeFeatureRuntime).GetMethod("TryEvaluateInitialTutorialCondition",
            BindingFlags.NonPublic | BindingFlags.Instance).Invoke(home, arguments);
        Require(supported, "The original no-tip condition has a runtime binding: " + arguments[3]);
        return (bool)arguments[2];
    }

    private IEnumerator CheckCharacterPopupGate(HomeTutorialRunner runner)
    {
        Require(home.Hud.CharacterPageOpen && home.Hud.AnyModalOpen,
            "The character tab continues to block scene movement input.");
        Require(OriginalNoTipCondition(), "An ordinary character tab does not block the next original guide.");
        // Freeze the unfinished guide and release its presentation before probing
        // the real popup. This test does not complete or skip a story node.
        home.enabled = false;
        runner?.Suspend();
        yield return null;
        var weapon = home.NativeStorageStoryNodes.GetNode("CharacterPanel.WeaponBtn");
        var weaponButton = weapon.GetComponent<Button>();
        Require(weaponButton && weaponButton.isActiveAndEnabled && weaponButton.IsInteractable(),
            "The original weapon button is interactive: button=" + (weaponButton ? weaponButton.enabled + ":" + weaponButton.interactable : "missing")
            + "; groups=" + string.Join(",", weapon.GetComponentsInParent<CanvasGroup>(true)
                .Select(value => value.name + ":" + value.interactable + ":" + value.blocksRaycasts)));
        bool clicked = false;
        float deadline = Time.realtimeSinceStartup + 30;
        while (!clicked && Time.realtimeSinceStartup < deadline)
        {
            clicked = ClickObject(weapon, waitForHit: true);
            yield return null;
        }
        Require(clicked, "The actual weapon slot accepts a native pointer click.");
        yield return null;
        var slots = Object.FindObjectOfType<Zjcs.Presentation.Character.CharacterEquipSlots>();
        Require(slots && slots.IsOpen, "The equipment popup is open without wearing an item: " + slots?.LastMessage);
        Require(!OriginalNoTipCondition(), "The real equipment-list popup blocks the no-tip condition.");
        yield return new WaitForSeconds(.3f);
        yield return Capture("initial-character-equipment-list.png");
        slots.CloseList();
        yield return null;
        Require(OriginalNoTipCondition(), "Closing the popup releases the condition while the character tab stays open.");
        Require(runner == null || !runner.IsGuideCompleted("FirstWearEquip"), "Popup probing does not complete the equipment guide.");
        Debug.Log("INITIAL_MAINLINE_POPUP_GATE_PASSED: ordinary character tab, real equipment popup, close, unchanged pending story.");
    }

    private void Click(Button button)
        => ClickObject(button.gameObject, waitForHit: true);

    private void ClickWindowBackdrop()
    {
        var bagClose = home.NativeStorageStoryNodes.GetNode("PlayerBagPanel.CloseBtn");
        if (bagClose && bagClose.activeInHierarchy) { ClickObject(bagClose, waitForHit: true); return; }
        var pointer = new PointerEventData(EventSystem.current) {
            position = new Vector2(Screen.width * .5f, 20), button = PointerEventData.InputButton.Left };
        var hits = new List<RaycastResult>(); EventSystem.current.RaycastAll(pointer, hits);
        // Hiding can finish during the preceding capture. Retry from the
        // bounded owner loop without clicking the page behind the window.
        if (hits.Count == 0 || !hits[0].gameObject.name.Contains("BlurMask")) return;
        ExecuteEvents.ExecuteHierarchy(hits[0].gameObject, pointer, ExecuteEvents.pointerDownHandler);
        ExecuteEvents.ExecuteHierarchy(hits[0].gameObject, pointer, ExecuteEvents.pointerUpHandler);
        ExecuteEvents.ExecuteHierarchy(hits[0].gameObject, pointer, ExecuteEvents.pointerClickHandler);
    }

    private bool ClickObject(GameObject target, bool findExposedPoint = false, bool waitForHit = false)
    {
        Canvas.ForceUpdateCanvases();
        var rect = (RectTransform)target.transform;
        var canvas = target.GetComponentInParent<Canvas>().rootCanvas;
        Vector2 point = RectTransformUtility.WorldToScreenPoint(canvas.renderMode == RenderMode.ScreenSpaceOverlay
            ? null : canvas.worldCamera, rect.TransformPoint(rect.rect.center));
        var pointer = new PointerEventData(EventSystem.current) { position = point, button = PointerEventData.InputButton.Left };
        var hits = new List<RaycastResult>(); EventSystem.current.RaycastAll(pointer, hits);
        bool HitsTarget() => hits.Count > 0 && (hits[0].gameObject == target || hits[0].gameObject.transform.IsChildOf(target.transform));
        if (!HitsTarget() && findExposedPoint)
        {
            // The original full-screen CloseObj is behind its reward viewport.
            // Click an exposed part of that same button, as a player would.
            foreach (var sample in new[] { new Vector2(.5f, .05f), new Vector2(.5f, .95f), new Vector2(.05f, .5f), new Vector2(.95f, .5f) })
            {
                Vector2 local = rect.rect.min + Vector2.Scale(rect.rect.size, sample);
                pointer.position = RectTransformUtility.WorldToScreenPoint(canvas.renderMode == RenderMode.ScreenSpaceOverlay
                    ? null : canvas.worldCamera, rect.TransformPoint(local));
                hits.Clear(); EventSystem.current.RaycastAll(pointer, hits);
                if (HitsTarget()) break;
            }
        }
        // Original show/typewriter transitions can expose an active NextBtn
        // before its graphics receive hits. Retry on a later frame without
        // dispatching through the covering window.
        if (waitForHit && !HitsTarget()) return false;
        Require(HitsTarget(),
            "Original guided control is the top simulated UI hit: " + target.name + ":" + string.Join(",", hits.Select(hit => hit.gameObject.name))
            + "; canvases=" + string.Join(";", home.Hud.CanvasTransform.GetComponentsInChildren<Canvas>(true)
                .Select(value => value.name + ":active=" + value.gameObject.activeInHierarchy + ":override="
                    + value.overrideSorting + ":layer=" + value.sortingLayerID + ":order=" + value.sortingOrder)));
        ExecuteEvents.ExecuteHierarchy(hits[0].gameObject, pointer, ExecuteEvents.pointerDownHandler);
        ExecuteEvents.ExecuteHierarchy(hits[0].gameObject, pointer, ExecuteEvents.pointerUpHandler);
        ExecuteEvents.ExecuteHierarchy(hits[0].gameObject, pointer, ExecuteEvents.pointerClickHandler);
        return true;
    }

    private IEnumerator Capture(string name)
    {
        yield return new WaitForEndOfFrame();
        var texture = ScreenCapture.CaptureScreenshotAsTexture();
        Require(texture && texture.width == 608 && texture.height == 1080, "Original portrait Game View rendered.");
        File.WriteAllBytes(Path.Combine(work, name), texture.EncodeToPNG());
        Object.Destroy(texture);
    }

    private static void Require(bool condition, string message)
    { if (!condition) throw new InvalidOperationException(message); }

    private sealed class NativePointer : Zjcs.Official.HomeSceneInput.IHomeSceneClickPointer
    {
        public bool LeftDown { get; private set; }
        public bool LeftUp { get; private set; }
        public Vector2 Position { get; private set; }
        public int Width => Screen.width;
        public int Height => Screen.height;
        public void Press(Vector2 point) { Position = point; LeftDown = true; LeftUp = false; }
        public void Release(Vector2 point) { Position = point; LeftDown = false; LeftUp = true; }
        public void Clear() { LeftDown = false; LeftUp = false; }
    }

    private sealed class CompletedHost : IHomeTutorialHost
    {
        public bool IsReady => false;
        public bool TryEvaluateCondition(Zjcs.Offline.Home.HomeTutorialGuide guide, Zjcs.Offline.Home.HomeTutorialNode node,
            out bool result, out string reason) { result = false; reason = null; throw new InvalidOperationException("Reopen is read-only."); }
        public HomeTutorialHostResult BeginOrResumeNode(Zjcs.Offline.Home.HomeTutorialGuide guide, Zjcs.Offline.Home.HomeTutorialNode node,
            IReadOnlyList<Zjcs.Offline.Home.HomeTutorialDialogue> dialogue, string receipt, bool resume, out string reason)
        { reason = null; throw new InvalidOperationException("Reopen is read-only."); }
        public HomeTutorialHostResult PollNode(Zjcs.Offline.Home.HomeTutorialGuide guide, Zjcs.Offline.Home.HomeTutorialNode node,
            string receipt, out string reason) { reason = null; throw new InvalidOperationException("Reopen is read-only."); }
        public void EndGuide(Zjcs.Offline.Home.HomeTutorialGuide guide, bool completed) { }
    }
}

#endif
