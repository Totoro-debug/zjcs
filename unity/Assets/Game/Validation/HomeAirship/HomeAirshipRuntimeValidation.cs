using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using Spine.Unity;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.Home;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.HomeFurniture;
using Zjcs.Official.HomeSceneInput;
using Zjcs.Official.HomeUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.SystemMessages;
using Zjcs.Official.WorldUI;
using Zjcs.Presentation.Home;
using Zjcs.Validation.HomeCommon;
using Object = UnityEngine.Object;
#if UNITY_EDITOR
using UnityEditor;
using UnityEditor.SceneManagement;
[InitializeOnLoad]
#endif
public static partial class HomeAirshipRuntimeValidation
{
    private const string Active = "HomeAirshipRuntimeValidation.Active";
    private static HomeFeatureRuntime home;
    private static int checks, errors;
    private static string Work => Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
    private static string SaveRoot => Environment.GetEnvironmentVariable("ZJCS_AIRSHIP_SAVE_ROOT");
    private static bool RebateOnly => Environment.GetEnvironmentVariable("ZJCS_AIRSHIP_REBATE_ONLY") == "1";
    private static bool FunctionalOnly => Environment.GetEnvironmentVariable("ZJCS_AIRSHIP_FUNCTIONAL_ONLY") == "1";
    private static bool DecorationsOnly => Environment.GetEnvironmentVariable("ZJCS_AIRSHIP_DECORATIONS_ONLY") == "1";
    private static readonly Pointer pointer = new Pointer();
    [Serializable] private sealed class Result { public bool passed; public int checks; public string error, scope; }
#if UNITY_EDITOR
    static HomeAirshipRuntimeValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state != PlayModeStateChange.EnteredPlayMode || !SessionState.GetBool(Active, false)) return;
            Application.runInBackground = true; AudioListener.volume = 0;
            Application.logMessageReceived += OnLog;
            new GameObject("AirshipRuntimeChecks").AddComponent<Runner>();
        };
    }
    public static void Run()
    {
        string project = Environment.GetEnvironmentVariable("ZJCS_AIRSHIP_PROJECT");
        if (string.IsNullOrEmpty(project) || Path.GetFullPath(Application.dataPath) != Path.Combine(Path.GetFullPath(project), "Assets"))
            throw new InvalidOperationException("Select the independent Airship validation project.");
        Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION", "1");
        Type.GetType("Zjcs.Editor.Home.HomeAcceptanceLauncher, Zjcs.Editor", true)
            .GetMethod("ConfigurePortraitGameView", BindingFlags.NonPublic | BindingFlags.Static)
            .Invoke(null, new object[] { 675, 1463 });
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Active, true); EditorApplication.EnterPlaymode();
    }
#endif
    private static void OnLog(string message, string stack, LogType type)
    {
        if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) errors++;
    }
    private static void Require(bool value, string message)
    {
        if (!value) throw new InvalidOperationException(message);
        Debug.Log("AIRSHIP_CHECK(" + (++checks) + "): " + message);
    }
    private static T Field<T>(object target, string name)
    {
        for (Type type = target.GetType(); type != null; type = type.BaseType)
        {
            var field = type.GetField(name, BindingFlags.Instance | BindingFlags.NonPublic | BindingFlags.Public);
            if (field != null) return (T)field.GetValue(target);
        }
        throw new MissingFieldException(name);
    }
    private static IEnumerator Frames(int count) { for (int i = 0; i < count; i++) yield return null; }
    private static IEnumerator Until(Func<bool> ready, string message)
    {
        float deadline = Time.realtimeSinceStartup + 180;
        while (!ready()) { if (Time.realtimeSinceStartup > deadline) throw new TimeoutException(message); yield return null; }
        Require(true, message);
    }
    private static void Finish(Exception failure)
    {
#if UNITY_EDITOR
        SessionState.SetBool(Active, false);
#endif
        Application.logMessageReceived -= OnLog;
        try { home?.Close(); } catch (Exception error) { failure ??= error; }
        if (failure == null && errors > 0) failure = new InvalidOperationException("Unexpected Unity errors: " + errors);
        File.WriteAllText(Path.Combine(Work, "airship-result.json"), JsonUtility.ToJson(new Result {
            passed = failure == null, checks = checks, error = failure?.ToString(), scope = RebateOnly ? "rebate" : DecorationsOnly ? "decorations" : FunctionalOnly ? "functional" : "all" }, true));
        if (failure != null) Debug.LogException(failure);
        else Debug.Log("HOME_AIRSHIP_RUNTIME_PASSED: " + checks);
#if UNITY_EDITOR
        EditorApplication.Exit(failure == null ? 0 : 1);
#else
        Application.Quit(failure == null ? 0 : 1);
#endif
    }
    private sealed class Runner : MonoBehaviour
    {
        private IEnumerator Start()
        {
            var stack = new Stack<IEnumerator>(); stack.Push(Check());
            while (stack.Count > 0)
            {
                bool more = false; Exception failure = null;
                try { more = stack.Peek().MoveNext(); } catch (Exception error) { failure = error; }
                if (failure != null) { Finish(failure); yield break; }
                if (!more) { stack.Pop(); continue; }
                if (stack.Peek().Current is IEnumerator nested) stack.Push(nested);
                else yield return stack.Peek().Current;
            }
            Finish(null);
        }
    }
    private sealed class Pointer : IHomeSceneClickPointer
    {
        public bool LeftDown { get; private set; }
        public bool LeftUp { get; private set; }
        public Vector2 Position { get; private set; }
        public int Width => Screen.width;
        public int Height => Screen.height;
        public void ClickScreen(Vector2 screen)
        {
            Position = screen;
            var input = Field<Zjcs.Offline.HomeSceneInput.OfflineHomeSceneInput>(home, "nativeSceneInput");
            LeftDown = true; input.Tick(); LeftDown = false; input.LateTick();
            LeftUp = true; input.Tick(); LeftUp = false; input.LateTick();
        }
        public void Click(Vector3 world)
        {
            Position = home.Scene.Camera.WorldToScreenPoint(world); Physics.SyncTransforms();
            Require(Position.x > 0 && Position.x < Screen.width && Position.y > 100 && Position.y < Screen.height - 100,
                "Native scene click is inside the rendered viewport: " + Position);
            Debug.Log("AIRSHIP_CLICK: " + world + "; screen=" + Position + "; camera=" + home.Scene.Camera.transform.position);
            var input = Field<Zjcs.Offline.HomeSceneInput.OfflineHomeSceneInput>(home, "nativeSceneInput");
            LeftDown = true; input.Tick(); LeftDown = false; input.LateTick();
            LeftUp = true; input.Tick(); LeftUp = false; input.LateTick();
        }
    }
    private static AirshipFurniture Actor => home.NativeFurnitureInstance(EFurniture.Airship).GetComponent<AirshipFurniture>();
    private static OfflineHomeFurnitureEntry Saved => home.Session.Furniture.SingleOrDefault(value => value.Type == 13);
    private static void Open()
    {
        home = HomeFeatureRuntime.BeginWithNativePointer("slot-1", SaveRoot, null, pointer);
        home.TutorialAutoStartEnabled = false;
    }
    private static void Focus()
    {
        var shape = Field<List<GameObject>>(Actor, "mTouchList").Select(value => value.GetComponent<BoxCollider>()).First(value => value);
        Vector3 center = shape.transform.TransformPoint(shape.center);
        Vector3 target = home.Scene.Position; target.x = center.x; target.y = center.y;
        home.Scene.Camera.transform.position = home.Scene.Clamp(target); Physics.SyncTransforms();
        Debug.Log("AIRSHIP_FOCUS: root=" + Actor.transform.position + "; authored touch=" + center + "; camera=" + home.Scene.Camera.transform.position);
    }
    private static void SetLevel(int level)
    {
        var configuration = OfficialCharacterAssetCatalog.LoadDefault().Load();
        Require(home.Profile.ApplyCharacterMutation(player => {
            player.Level = level; player.Experience = configuration.CumulativeLevelExperience[level];
        }, "airship-level:" + level).IsApplied, "Commit actual level " + level);
        Require(home.Profile.Save.Player.Level == level, "Actual saved level reaches " + level);
    }
    private static bool Shown<T>() where T : MonoBehaviour
    {
        var window = Object.FindObjectOfType<T>();
        return window && window.gameObject.activeInHierarchy && window.GetComponent<WorldPopupWindow>().State == WorldPopupWindow.EState.Show;
    }
    private static void CloseWindow<T>() where T : MonoBehaviour
    {
        var window = Object.FindObjectOfType<T>();
        Require(window, "Original window exists before dismissal");
        var close = window.GetComponentInChildren<CloseWindowBtn>(true);
        if (close)
        {
            var button = close.GetComponent<Button>();
            HomeValidationAudio.Click(button, () => HomeValidationInput.ClickVisible(button, Require),
                () => Field<AudioSource>(home.Hud, "partnerUiAudioSource"), Require);
        }
        else
        {
            var popup = window.GetComponent<WorldPopupWindow>();
            var mask = Object.FindObjectsOfType<WorldWindowMask>().Single(value => value.AttachWindow == popup);
            HomeValidationInput.ClickVisible(mask.Button, Require);
        }
    }
    private static IEnumerator Capture(string name)
    {
        foreach (var text in home.NativeFurnitureInstance(EFurniture.Airship).GetComponentsInChildren<TMPro.TMP_Text>(false))
            Debug.Log("AIRSHIP_TEXT: " + text.name + "=" + text.text + "; world=" + text.transform.position);
        yield return new WaitForEndOfFrame();
        ScreenCapture.CaptureScreenshot(Path.Combine(Work, name + ".png"));
        yield return Frames(2);
        Require(File.Exists(Path.Combine(Work, name + ".png")), "Rendered " + name);
    }
    private static IEnumerator Check()
    {
        string repository = Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_REPOSITORY_ROOT"));
        Require(Path.GetFullPath(SaveRoot).StartsWith(Path.Combine(repository, "output", "validation") + Path.DirectorySeparatorChar,
            StringComparison.OrdinalIgnoreCase), "Use an isolated save snapshot");
        if (!new ProfileSlotCatalog(SaveRoot).Contains("slot-1"))
        {
            Require(!FunctionalOnly && !DecorationsOnly, "A fresh character is only created for the complete unlock flow");
            var creation = Zjcs.Offline.CharacterCreation.CharacterCreationOfflineService.OpenDefault(SaveRoot);
            string slot = creation.CreateSlot();
            Require(slot == "slot-1", "Create the first character inside the empty isolated fixture");
            var draft = creation.OpenDraft(slot); draft.name = "飞艇测试";
            Require(creation.TryCreateCharacter(slot, draft, out string error), "Create an actual local character: " + error);
            Require(creation.TrySetInitialWeapon(slot,
                Zjcs.Offline.CharacterCreation.CharacterCreationOfflineService.SwordInitialWeaponType, out error),
                "Commit the actual initial weapon: " + error);
        }
        if (RebateOnly) { yield return CheckRebate(); yield break; }
        if (FunctionalOnly || DecorationsOnly)
        {
            Open(); yield return Frames(6); Focus();
            Require(Saved != null && Saved.Owned && !Saved.UnlockNoticePending, "Functional probe uses existing acknowledged ownership");
            if (DecorationsOnly) yield return CheckDecorations();
            else { yield return CheckFunctional(); yield return CheckIntroduction(); }
            yield break;
        }
        var profile = OfflineMainlineProgressSession.OpenCharacter(new ProfileSlotCatalog(SaveRoot), "slot-1");
        var configuration = OfficialCharacterAssetCatalog.LoadDefault().Load();
        Require(profile.ApplyCharacterMutation(player => {
            player.SubRank = 4;
            player.Level = 34; player.Experience = configuration.CumulativeLevelExperience[34];
        }, "airship-start").IsApplied, "Prepare level 34 before opening Home");
        Require(profile.Save.Player.Level == 34 && profile.Save.Player.SubRank == 4, "Fixture respects the official breakthrough level cap");
        Open(); yield return Frames(6); Focus();
        var progression = new OfflineHomeProgression(home.Rules);
        var context = Field<HomeConditionContext>(home, "context");
        Require(!progression.TryAutoRepairFurniture(home.Session, 7, context, "airship-no-manual-auto")
            && !home.HasFurnitureForSkin(7), "Absent automatic condition preserves manual free repair");
        Require(!progression.AcknowledgeFurnitureUnlock(home.Session, 13, "airship-unowned-ack"), "An unowned building cannot acknowledge an unlock");
        Require(Actor && Actor.AirshipServices != null && Actor.Services != null, "Bind original Airship services before activation");
        Require(Actor.GetState() == FurnitureBase.EFurnitureState.Locked && !home.HasFurnitureForSkin(13), "Level 34 remains locked");
        Require(Mathf.Abs(Actor.transform.position.x - -16.367000579833984f) < .001f, "Use official outdoor Airship slot");
        foreach (var banner in home.NativeFurnitureInstance(EFurniture.Airship).GetComponentsInChildren<AirShipBanner>(true))
            Require(banner.enabled && !banner.BannerServices.HasAirship && banner.TouchObjects.All(value => !value.activeInHierarchy), "The bound native preview keeps all billboard input inactive before ownership");
        SetLevel(35); yield return Frames(3);
        Require(Actor.GetState() == FurnitureBase.EFurnitureState.Locked, "Level 35 alone does not unlock the notice");
        Require(home.Profile.SetStoryProgress("NationShop_1", 1, 2, "airship-fixture-story").IsApplied, "Commit required story completion");
        yield return Frames(3);
        Require(Actor.GetState() == FurnitureBase.EFurnitureState.RepairNotice, "Level 35 and original story show repair notice");
        Require(Field<FurnitureBase.EFurnitureState>(Actor, "mFurnitureState") == FurnitureBase.EFurnitureState.RepairNotice,
            "Notice eligibility updates the rendered native state from Locked");
        Require(home.NativeFurnitureInstance(EFurniture.Airship).GetComponentsInChildren<TMPro.TMP_Text>(false).Any(value => value.text.Contains("40")),
            "Original notice renders its actual level 40 requirement");
        yield return Capture("01-airship-notice");
        SetLevel(39); yield return Frames(3);
        Require(!home.HasFurnitureForSkin(13), "No early automatic repair at level 39");
        string inventory = Newtonsoft.Json.JsonConvert.SerializeObject(home.Profile.Save.Player.Inventory);
        string savePath = Field<string>(home.Session, "savePath");
        using (var locked = File.Open(savePath, FileMode.Open, FileAccess.Read, FileShare.Read))
        {
            SetLevel(40); yield return Frames(5);
            Require(!home.HasFurnitureForSkin(13) && !(Saved?.UnlockNoticePending ?? false), "Write failure leaves ownership and pending notification untouched");
            var collider = Field<List<GameObject>>(Actor, "mTouchList").Select(value => value.GetComponent<Collider>())
                .First(value => value && value.enabled && value.gameObject.activeInHierarchy);
            pointer.Click(collider.bounds.center);
            yield return Until(() => Shown<FurnitureRepairDialog>(), "Original Airship repair window opens through injected scene input");
        }
        yield return Until(() => home.HasFurnitureForSkin(13), "Level 40 automatically commits free repair after retry");
        Require(Saved.Owned && Saved.UnlockNoticePending, "Ownership and pending unlock notice share one save transaction");
        Require(!Object.FindObjectOfType<FurnitureRepairedNotifyDialog>(), "Defer unlock presentation while another native window is open");
        CloseWindow<FurnitureRepairDialog>();
        yield return Until(() => Shown<FurnitureRepairedNotifyDialog>(), "Show original unlock success animation after the modal closes");
        yield return Capture("02-airship-unlock");
        int repairReceipts = home.Session.Save.AppliedReceipts.Count(value => value == "home:auto-repair:slot-1:13");
        Require(repairReceipts == 1, "Commit automatic repair exactly once");
        Require(Newtonsoft.Json.JsonConvert.SerializeObject(home.Profile.Save.Player.Inventory) == inventory, "Automatic repair consumes no items and creates no trade inventory");
        home.Close(); home = null; yield return Frames(4);
        Open(); yield return Frames(6); Focus();
        yield return Until(() => Shown<FurnitureRepairedNotifyDialog>(), "Cold reload restores an unacknowledged unlock notification");
        Require(home.Session.Save.AppliedReceipts.Count(value => value == "home:auto-repair:slot-1:13") == 1, "Cold reload does not repeat repair");
        yield return Capture("03-airship-unlock-restored");
        savePath = Field<string>(home.Session, "savePath");
        using (var locked = File.Open(savePath, FileMode.Open, FileAccess.Read, FileShare.Read))
        {
            CloseWindow<FurnitureRepairedNotifyDialog>();
            yield return Until(() => !home.Hud.AnyModalOpen, "Acknowledgement write failure still closes the native window");
            Require(Saved.UnlockNoticePending, "Acknowledgement write failure retains the durable pending notification");
        }
        yield return Until(() => Shown<FurnitureRepairedNotifyDialog>(), "Uncommitted acknowledgement can retry the original notification");
        CloseWindow<FurnitureRepairedNotifyDialog>();
        yield return Until(() => Saved != null && !Saved.UnlockNoticePending, "Closing native notification durably acknowledges it");
        home.Close(); home = null; yield return Frames(4);
        Open(); yield return Frames(6); Focus();
        yield return CheckFunctional();
        yield return CheckDecorations();
        yield return CheckIntroduction();
    }

    private static IEnumerator CheckFunctional()
    {
        Require(!home.Hud.AnyModalOpen && Actor.GetState() == FurnitureBase.EFurnitureState.Functional, "Cold reload retains functional state without replaying acknowledged UI");
        foreach (var banner in home.NativeFurnitureInstance(EFurniture.Airship).GetComponentsInChildren<AirShipBanner>(true))
            Require(banner.enabled && banner.BannerServices.HasAirship, "Functional state retains the actually bound native activity banner");
        var skeleton = Field<SkeletonAnimation>(Actor, "mAirship");
        Require(skeleton.AnimationState.GetCurrent(0)?.Loop == true, "Functional original Airship plays its looping animation");
        var backgrounds = Field<List<SpriteRenderer>>(Actor, "mItemBgList");
        Require(backgrounds.All(value => value.sprite == Zjcs.Offline.HomeAirship.OfflineHomeAirshipAssets.LoadDefault().RepairedBackground), "Native repaired backgrounds match their source binding");
        Require(Field<List<SpriteRenderer>>(Actor, "mLightSpriteRenderers").All(value => value.material.GetFloat("_LightAtten") == 1), "Native repaired lights are enabled");
        var touch = Field<List<GameObject>>(Actor, "mTouchList").Select(value => value.GetComponent<Collider>())
            .First(value => value && value.enabled && value.gameObject.activeInHierarchy);
        ClickAirshipHull();
        Require(Field<TMPro.TMP_Text>(home.Hud, "toast").text == "交易所与拍卖已按离线范围关闭", "Native click displays the confirmed offline trade policy");
        var message = Object.FindObjectOfType<SystemMsgPanel>();
        Require(message && Object.FindObjectsOfType<SystemMsgPanel>(true).Length == 1 && !GameObject.Find("HomeToast"),
            "Home uses one original system-message panel and creates no reconstructed toast");
        var template = Resources.Load<GameObject>("UI/SystemMessages/SystemMsgPanel").GetComponent<SystemMsgPanel>();
        Require(message.ShowStayTime == template.ShowStayTime && message.GetComponent<Canvas>().sortingOrder == template.GetComponent<Canvas>().sortingOrder,
            "Native system message retains its source stay time and canvas order");
        var animator = message.GetComponentInChildren<Animator>(true);
        yield return Until(() => animator.GetCurrentAnimatorStateInfo(0).IsName("Show"), "The actual native message controller enters Show");
        yield return new WaitForSeconds(.25f);
        yield return Capture("04-airship-functional");
        yield return Frames(3);
        Require(!home.Hud.AnyModalOpen, "Offline trade click creates no placeholder trade window");
        yield return CheckNativeMessageWindows(message, animator);
        Require(errors == 0, "No Unity errors during actual Home flow");
    }

    private static IEnumerator CheckNativeMessageWindows(SystemMsgPanel message, Animator animator)
    {
        home.Hud.ShowNotice("原生系统消息覆盖层验证");
        ClickBed();
        yield return Until(() => Shown<FurnitureRepairDialog>(), "A real Bed repair window opens beneath the message overlay");
        int firstOrder = Object.FindObjectOfType<FurnitureRepairDialog>().GetComponent<WorldPopupWindow>().Canvas.sortingOrder;
        Require(firstOrder < message.GetComponent<Canvas>().sortingOrder, "Opening a native repair window excludes the fixed system-message layer");
        home.Hud.ShowNotice("后续消息替换前一条");
        Require(message.MsgText.Text == "后续消息替换前一条", "A later Home message replaces the previous native coroutine");
        yield return Until(() => animator.GetCurrentAnimatorStateInfo(0).IsName("Show"), "The replacement uses the original Show state");
        yield return new WaitForSeconds(.25f);
        yield return Capture("05-native-message-over-repair");
        CloseWindow<FurnitureRepairDialog>();
        yield return Until(() => !home.Hud.AnyModalOpen, "The native system-message overlay does not intercept the repair mask input");
        ClickBed();
        yield return Until(() => Shown<FurnitureRepairDialog>(), "A later native repair window opens after the message was used");
        Require(Object.FindObjectOfType<FurnitureRepairDialog>().GetComponent<WorldPopupWindow>().Canvas.sortingOrder == firstOrder,
            "Reopening a window does not grow its order past the fixed overlay");
        home.Hud.ShowNotice("原生消息仍在窗口上方");
        yield return Until(() => animator.GetCurrentAnimatorStateInfo(0).IsName("Show"), "A repeated native message remains usable with a modal open");
        yield return new WaitForSeconds(.25f);
        yield return Capture("06-native-message-reused");
        yield return Until(() => animator.GetCurrentAnimatorStateInfo(0).IsName("Hide"), "The native scaled stay time selects its own Hide state");
        message.gameObject.SetActive(false);
        home.Hud.ShowNotice("恢复后的原生提示");
        Require(message.gameObject.activeInHierarchy && message.MsgText.Text == "恢复后的原生提示", "Home reactivation reconnects the original broadcast subscription");
        CloseWindow<FurnitureRepairDialog>();
        yield return Until(() => !home.Hud.AnyModalOpen, "Dismiss the second native repair window through real UI input");
    }

    private static void ClickBed()
    {
        var bed = home.NativeFurnitureInstance(EFurniture.Bed).GetComponent<FurnitureBase>();
        Require(bed.GetState() == FurnitureBase.EFurnitureState.CanRepair, "The isolated Bed is eligible for its real repair window");
        var collider = Field<List<GameObject>>(bed, "mTouchList").Select(value => value.GetComponent<Collider>())
            .First(value => value && value.enabled && value.gameObject.activeInHierarchy);
        var position = home.Scene.Position;
        position.x = collider.bounds.center.x; position.y = collider.bounds.center.y;
        home.Scene.Camera.transform.position = home.Scene.Clamp(position);
        Physics.SyncTransforms();
        pointer.Click(collider.bounds.center);
    }
}
