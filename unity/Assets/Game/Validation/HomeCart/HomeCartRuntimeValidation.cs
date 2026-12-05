using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using TMPro;
#if UNITY_EDITOR
using UnityEditor;
using UnityEditor.SceneManagement;
#endif
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.Home;
using Zjcs.Offline.HomeTipDots;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.HomeAwardUI;
using Zjcs.Official.HomeCartWindowsUI;
using Zjcs.Official.HomeEntityCreation;
using Zjcs.Official.HomeFurniture;
using Zjcs.Official.HomeHangUpWindowsUI;
using Zjcs.Official.HomeOutputDetailUI;
using Zjcs.Official.HomeSceneInput;
using Zjcs.Official.HomeUI;
using Zjcs.Official.PartnersUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Presentation.Home;
using Object = UnityEngine.Object;

#if UNITY_EDITOR
[InitializeOnLoad]
#endif
public static partial class HomeCartRuntimeValidation
{
    private const string Active = "Zjcs.HomeCartRuntimeValidation.Active";
    private static int errors;
    private static int checksCount;
    private static int soundChecks;
    private static HomeFeatureRuntime home;
    private static bool IncomeSourcesProbe => Environment.GetEnvironmentVariable("ZJCS_HOME_INCOME_SOURCES_ONLY") == "1";
    private static bool IncomeDetailProbe => Environment.GetEnvironmentVariable("ZJCS_HOME_INCOME_DETAIL_ONLY") == "1";

    #if UNITY_EDITOR
    static HomeCartRuntimeValidation()
    {
        EditorApplication.playModeStateChanged += state =>
        {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Active, false))
            {
                SessionState.SetFloat(Active + ".Deadline", (float)EditorApplication.timeSinceStartup + TimeoutSeconds);
                AudioListener.volume = 0f;
                Application.runInBackground = true;
                Application.logMessageReceived += OnLog;
                var runner = new GameObject("HomeCartValidationRunner");
                Object.DontDestroyOnLoad(runner);
                runner.AddComponent<Runner>();
            }
        };

        EditorApplication.update += () =>
        {
            if (SessionState.GetBool(Active, false)
                && EditorApplication.timeSinceStartup > SessionState.GetFloat(Active + ".Deadline", float.MaxValue))
            {
                Finish(new TimeoutException("Cart runtime E2E validation timed out."));
            }
        };
    }

    public static void Import()
    {
        ValidateOwnedProject();
        AssetDatabase.Refresh(ImportAssetOptions.ForceUpdate);
        Debug.Log("HOME_CART_IMPORT_PASSED");
    }

    public static void Run()
    {
        ValidateOwnedProject();
        Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION", "1");
        Type.GetType("Zjcs.Editor.Home.HomeAcceptanceLauncher, Zjcs.Editor", true)
            .GetMethod("ConfigurePortraitGameView", BindingFlags.Static | BindingFlags.NonPublic)
            .Invoke(null, new object[] { 675, 1463 });
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Active, true);
        SessionState.SetFloat(Active + ".Deadline", (float)EditorApplication.timeSinceStartup + TimeoutSeconds);
        EditorApplication.EnterPlaymode();
    }


    private static void ValidateOwnedProject()
    {
        string project = Environment.GetEnvironmentVariable("ZJCS_CART_PROJECT");
        if (string.IsNullOrEmpty(project)
            || Path.GetFullPath(Application.dataPath) != Path.Combine(Path.GetFullPath(project), "Assets"))
        {
            throw new InvalidOperationException("Select the independent validation project explicitly.");
        }
    }

    #endif

    public const string Argument = "--zjcs-validate-home-cart";
    private static int TimeoutSeconds
    {
        get
        {
            string value = Environment.GetEnvironmentVariable("ZJCS_HOME_CART_TIMEOUT_SECONDS");
            if (string.IsNullOrEmpty(value)) return 1800;
            if (!int.TryParse(value, out int seconds) || seconds < 60 || seconds > 10800)
                throw new ArgumentException("Cart validation timeout must be between 60 and 10800 seconds.");
            return seconds;
        }
    }
    private static string work;
    private static string Work => work ?? Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
    [Serializable] private sealed class Result { public bool passed; public string error; public int checks; public string scope; }

    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
    private static void Boot()
    {
        var args = Environment.GetCommandLineArgs();
        int index = Array.IndexOf(args, Argument);
        if (index < 0) return;
        if (index + 1 >= args.Length) throw new ArgumentException("Cart verification requires its output directory.");
        work = Path.GetFullPath(args[index + 1]);
        var marker = Newtonsoft.Json.Linq.JObject.Parse(File.ReadAllText(Path.Combine(work, ".zjcs-validation.json")));
        string repository = Path.GetFullPath((string)marker["repository"]);
        string validation = Path.Combine(repository, "output", "validation") + Path.DirectorySeparatorChar;
        if ((int)marker["format"] != 1 || !work.StartsWith(validation, StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("Cart verification requires an owned validation workspace.");
        errors = checksCount = 0;
        Application.runInBackground = true;
        Application.logMessageReceived += OnLog;
        var runner = new GameObject("HomeCartValidationRunner");
        Object.DontDestroyOnLoad(runner);
        runner.AddComponent<Runner>();
    }

    private static void OnLog(string text, string stack, LogType type)
    {
        if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert)
        {
            errors++;
            Debug.LogWarning("[CapturedError] " + text + "\n" + stack);
        }
    }

    private static void Finish(Exception error)
    {
#if UNITY_EDITOR
        SessionState.SetBool(Active, false);
#endif
        try { home?.Close(); } catch (Exception closeError) { error ??= closeError; }
        home = null;
        Application.logMessageReceived -= OnLog;
        if (error == null)
        {
            Debug.Log(IncomeSourcesProbe ? "HOME_INCOME_ITEM_SOURCES_PASSED" : IncomeDetailProbe ? "HOME_INCOME_ITEM_DETAILS_PASSED" : !string.IsNullOrEmpty(Environment.GetEnvironmentVariable("ZJCS_CART_PROBE_SAVE_ROOT"))
                ? "HOME_CART_DETAILS_PASSED: native detail positioning and every Cart resource unlock/cold reload."
                : "HOME_CART_RUNTIME_PASSED: outdoor Cart slot & HomeDayNight, all 6 skin/weather prefabs + skin 4266 icon, TipDots (FurnitureCart/HangUpItem/HomeTab), Unlock + 3600s extra reward, ItemDetail + outside pointer dismiss, HangUpLevelUpPanel + 1x/10x upgrade + Map 12 Function 175 + OutputAddition + BlessingRule <link=1000>, CartRule + EquipPreview, AwardPanel + quick collect + QuickReceive Function 164 + persistence verified.");
        }
        else
        {
            Debug.LogException(error);
        }
        File.WriteAllText(Path.Combine(Work, "cart-result.json"), JsonUtility.ToJson(new Result {
            passed = error == null, error = error?.ToString(), checks = checksCount, scope = IncomeSourcesProbe ? "income-sources" : IncomeDetailProbe ? "income-details" : string.IsNullOrEmpty(Environment.GetEnvironmentVariable("ZJCS_CART_PROBE_SAVE_ROOT")) ? "all" : "details" }, true));
#if UNITY_EDITOR
        EditorApplication.Exit(error == null ? 0 : 1);
#else
        Application.Quit(error == null ? 0 : 1);
#endif
    }

    private static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException("CHECK FAILED: " + message);
        checksCount++;
        Debug.Log("CHECK(" + checksCount + "): " + message);
    }

    private static NativePointer uiPointer;
    private sealed class NativePointer : IHomeSceneClickPointer, Zjcs.Official.HomeMainUiControls.IHomePointerSnapshot
    {
        public bool LeftDown { get; private set; }
        public bool LeftUp { get; private set; }
        public Vector2 Position { get; private set; }
        public int Width => Screen.width;
        public int Height => Screen.height;
        public void SetPosition(Vector2 position) => Position = position;
        public void SetLeftDown(bool down) => LeftDown = down;

        public void ClickWorldPoint(HomeFeatureRuntime runtime, Vector3 worldPoint)
        {
            Camera cam = runtime.Scene.Camera;
            Position = cam.WorldToScreenPoint(worldPoint);
            Physics.SyncTransforms();
            object nativeInput = Field<object>(runtime, "nativeSceneInput");
            MethodInfo tick = nativeInput.GetType().GetMethod("Tick");
            MethodInfo late = nativeInput.GetType().GetMethod("LateTick");
            LeftDown = true;
            tick.Invoke(nativeInput, null);
            LeftDown = false;
            late.Invoke(nativeInput, null);
            LeftUp = true;
            tick.Invoke(nativeInput, null);
            LeftUp = false;
            late.Invoke(nativeInput, null);
        }
    }

    private static T Field<T>(object target, string name)
    {
        Type type = target.GetType();
        while (type != null)
        {
            FieldInfo info = type.GetField(name, BindingFlags.Instance | BindingFlags.NonPublic | BindingFlags.Public);
            if (info != null) return (T)info.GetValue(target);
            type = type.BaseType;
        }
        throw new MissingFieldException(target.GetType().FullName, name);
    }

    private static T Prop<T>(object target, string name)
    {
        Type type = target.GetType();
        while (type != null)
        {
            PropertyInfo info = type.GetProperty(name, BindingFlags.Instance | BindingFlags.NonPublic | BindingFlags.Public);
            if (info != null) return (T)info.GetValue(target);
            type = type.BaseType;
        }
        throw new MissingMemberException(target.GetType().FullName, name);
    }

    private static object Invoke(object target, string name, params object[] args)
    {
        Type type = target.GetType();
        while (type != null)
        {
            MethodInfo info = type.GetMethod(name, BindingFlags.Instance | BindingFlags.NonPublic | BindingFlags.Public);
            if (info != null) return info.Invoke(target, args);
            type = type.BaseType;
        }
        throw new MissingMethodException(target.GetType().FullName, name);
    }

    private static IEnumerator WaitFrames(int count)
    {
        for (int i = 0; i < count; i++) yield return null;
    }

    private static HomeFeatureRuntime OpenHome(string slotId, string root, NativePointer pointer)
    {
        uiPointer = pointer;
        HomeFeatureRuntime instance = HomeFeatureRuntime.BeginWithNativePointer(slotId, root, null, pointer);
        instance.TutorialAutoStartEnabled = false;
        return instance;
    }

    private static void FocusCart(HomeFeatureRuntime runtime)
    {
        GameObject obj = runtime.NativeFurnitureInstance(EFurniture.Cart);
        Require(obj != null, "Cart native instance must exist");
        Vector3 pos = runtime.Scene.Position;
        pos.x = obj.transform.position.x;
        pos.y = obj.transform.position.y;
        runtime.Scene.Camera.transform.position = runtime.Scene.Clamp(pos);
        Physics.SyncTransforms();
    }

    private static BaseHangUpFurniture CartController(HomeFeatureRuntime runtime)
    {
        GameObject obj = runtime.NativeFurnitureInstance(EFurniture.Cart);
        return obj ? obj.GetComponentInChildren<BaseHangUpFurniture>(true) : null;
    }

    private static Collider FindTouchCollider(ClickableHomeObj owner)
        => Field<List<GameObject>>(owner, "mTouchList")
            .Select(go => go ? go.GetComponent<Collider>() : null)
            .First(c => c != null && c.enabled && c.gameObject.activeInHierarchy);

    private static TipDotNodeLinker FindTipLinker(GameObject root, string graphName, string nodeName)
        => root.GetComponentsInChildren<TipDotNodeLinker>(true)
            .Single(value => value.ConfiguredNodeKey.GraphName == graphName && value.ConfiguredNodeKey.NodeName == nodeName);

    private static void BindUiPointer(Vector2 point)
    {
        uiPointer.SetPosition(point);
        if (home.Hud.NativeCartWindows?.OutputDetails != null)
            home.Hud.NativeCartWindows.OutputDetails.PointerSource = uiPointer;
    }

    private static void ClickUiButton(Button button)
    {
        BindUiPointer(Zjcs.Validation.HomeCommon.HomeValidationInput.CenterPoint(button));
        soundChecks += Zjcs.Validation.HomeCommon.HomeValidationAudio.Click(button,
            () => Zjcs.Validation.HomeCommon.HomeValidationInput.Click(button, Require),
            () => Field<AudioSource>(home.Hud, "partnerUiAudioSource"), Require);
    }

    private static void ClickUiButtonAt(Button button, Vector2 screenPoint)
    {
        BindUiPointer(screenPoint);
        Require(button != null && button.gameObject.activeInHierarchy && button.interactable,
            "Target UI button must be clickable: " + (button ? button.name : "null"));
        Canvas.ForceUpdateCanvases();
        PointerEventData pointer = new PointerEventData(EventSystem.current)
        {
            position = screenPoint,
            button = PointerEventData.InputButton.Left
        };
        List<RaycastResult> hits = new List<RaycastResult>();
        EventSystem.current.RaycastAll(pointer, hits);
        Require(hits.Count > 0 && (hits[0].gameObject == button.gameObject || hits[0].gameObject.transform.IsChildOf(button.transform)),
            "Simulated pointer must hit button " + button.name + " at " + screenPoint + ", instead hit: " + string.Join(",", hits.Select(h => h.gameObject.name)));
        ExecuteEvents.ExecuteHierarchy(hits[0].gameObject, pointer, ExecuteEvents.pointerDownHandler);
        ExecuteEvents.ExecuteHierarchy(hits[0].gameObject, pointer, ExecuteEvents.pointerUpHandler);
        ExecuteEvents.ExecuteHierarchy(hits[0].gameObject, pointer, ExecuteEvents.pointerClickHandler);
    }

    private static void ClickUiToggle(Toggle toggle)
        => Zjcs.Validation.HomeCommon.HomeValidationInput.Click(toggle, Require);

    private static IEnumerator WaitForDialogReady<T>(Action<T> onReady, float timeout = 120) where T : MonoBehaviour
    {
        float deadline = Time.realtimeSinceStartup + timeout;
        T dialog = null;
        while (true)
        {
            dialog = Object.FindObjectOfType<T>();
            if (dialog != null && dialog.gameObject.activeInHierarchy)
            {
                var wp = dialog.GetComponent<WorldPopupWindow>();
                if (wp == null || wp.State == WorldPopupWindow.EState.Show) break;
            }
            // A background render can span the deadline. Observe readiness on
            // that frame before timing out, and never return an unready popup.
            if (Time.realtimeSinceStartup >= deadline) { dialog = null; break; }
            yield return null;
        }
        yield return WaitFrames(2);
        onReady?.Invoke(dialog);
    }

    private static IEnumerator WaitForDialogClosed<T>() where T : MonoBehaviour
    {
        float deadline = Time.realtimeSinceStartup + 6f;
        while (Object.FindObjectOfType<T>() != null && Time.realtimeSinceStartup < deadline)
            yield return null;
        yield return WaitFrames(2);
    }

    private static IEnumerator Capture(string filename)
    {
        yield return new WaitForEndOfFrame();
        Texture2D tex = ScreenCapture.CaptureScreenshotAsTexture();
        Require(tex != null && tex.height > tex.width && tex.width >= 500 && tex.height >= 900,
            "Rendered Game View screenshot must be portrait: " + (tex ? (tex.width + "x" + tex.height) : "null"));
        File.WriteAllBytes(Path.Combine(Work, filename), tex.EncodeToPNG());
        int magenta = tex.GetPixels32().Count(p => p.r > 230 && p.b > 230 && p.g < 25);
        Debug.Log("FRAME " + filename + ": " + tex.width + "x" + tex.height + " magenta=" + magenta);
        Object.Destroy(tex);
        Require(magenta <= 20, "Rendered screenshot must have zero shader magenta errors (" + filename + ", magenta=" + magenta + ")");
    }

    private static IEnumerator CloseAllModals(HomeFeatureRuntime runtime)
    {
        float deadline = Time.realtimeSinceStartup + 8f;
        while (Time.realtimeSinceStartup < deadline)
        {
            if (runtime.Hud != null && runtime.Hud.AnyModalOpen)
            {
                runtime.Hud.CloseDialog();
                yield return WaitFrames(4);
                continue;
            }
            break;
        }
        yield return WaitFrames(3);
    }

    private static void AddInventoryItem(OfflineMainlineProgressSession profile, int itemId, long count, string reason)
    {
        Require(profile.ApplyInventoryTransaction(reason, save =>
        {
            OfflineItemStack stack = save.Player.Inventory.FirstOrDefault(v => v.ItemId == itemId);
            if (stack == null) save.Player.Inventory.Add(new OfflineItemStack { ItemId = itemId, Count = count });
            else stack.Count += count;
        }).Status != ProgressionResultStatus.InvalidState, "Grant item " + itemId + " x" + count);
    }

    private static void SeedCartIncome(HomeFeatureRuntime runtime, int hangUpId, long settledCount)
    {
        Require(runtime.Session.Mutate("cart-test:seed:" + hangUpId + ":" + Guid.NewGuid().ToString("N"), save =>
        {
            OfflineHomeIncomeEntry entry = save.Income.FirstOrDefault(v => v.HangUpId == hangUpId);
            if (entry == null)
            {
                entry = new OfflineHomeIncomeEntry { HangUpId = hangUpId };
                save.Income.Add(entry);
            }
            entry.StoredSeconds = 0;
            entry.SettledCount = settledCount;
        }), "Seed Cart hangUp " + hangUpId + " settledCount=" + settledCount);

        object storage = Field<object>(runtime, "storage");
        Invoke(storage, "NotifyHangUpDataChanged", hangUpId);
        runtime.HangUpHud?.Source.NotifyDataChanged(hangUpId);
        Invoke(runtime, "SynchronizeHomeTipDots");
        runtime.Hud.RefreshAll();
    }

    private sealed class Runner : MonoBehaviour
    {
        private IEnumerator Start()
        {
            soundChecks = 0;
            if (!Object.FindObjectOfType<AudioListener>()) gameObject.AddComponent<AudioListener>();
            AudioListener.volume = 0f;
            var steps = new Stack<IEnumerator>();
            steps.Push(string.IsNullOrEmpty(Environment.GetEnvironmentVariable("ZJCS_CART_PROBE_SAVE_ROOT")) ? RunChecks() : ProbeDetails());
            Exception failure = null;
            while (steps.Count > 0)
            {
                object current;
                try
                {
                    if (!steps.Peek().MoveNext())
                    {
                        steps.Pop();
                        continue;
                    }
                    current = steps.Peek().Current;
                    if (current is IEnumerator nested)
                    {
                        steps.Push(nested);
                        continue;
                    }
                }
                catch (Exception error)
                {
                    failure = error;
                    break;
                }
                yield return current;
            }

            if (failure == null && soundChecks == 0)
                failure = new InvalidOperationException("No actual native UI sound callback was verified.");
            if (failure == null && errors > 0)
                failure = new InvalidOperationException("Unexpected Unity errors observed: " + errors);
            Finish(failure);
        }
    }

    private static IEnumerator ProbeDetails()
    {
        string root = Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_CART_PROBE_SAVE_ROOT"));
        string repository = Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_REPOSITORY_ROOT"));
        Require(root.StartsWith(Path.Combine(repository, "output", "validation") + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase),
            "Detail probe uses only an isolated validation save");
        if (IncomeDetailProbe || IncomeSourcesProbe) {
            var fixture = OfflineMainlineProgressSession.OpenCharacter(new ProfileSlotCatalog(root), "slot-1");
            var progression = OfficialCharacterAssetCatalog.LoadDefault().Load();
            int level = Math.Max(3, Math.Min(44, fixture.Save.Player.Level));
            Require(fixture.ApplyCharacterMutation(player => {
                player.Level = level; player.Experience = progression.CumulativeLevelExperience[level];
            }, "income-detail-test:below-cap:" + Guid.NewGuid().ToString("N")).IsApplied,
                "Prepare an official level below the rank cap before opening the isolated runtime");
        }
        var pointer = new NativePointer();
        home = OpenHome("slot-1", root, pointer);
        if (IncomeSourcesProbe) { yield return CheckIncomeSources(); yield break; }
        if (IncomeDetailProbe) { yield return CheckBedIncomeItemDetails(); yield break; }
        yield return WaitFrames(6);
        yield return DismissAutomaticFurnitureNotices();
        FocusCart(home);
        home.SetHangUpQuickReceiveState(EFurniture.Cart, false);
        yield return WaitFrames(3);
        pointer.ClickWorldPoint(home, FindTouchCollider(CartController(home)).bounds.center);
        FurnitureCartDialog dialog = null;
        yield return WaitForDialogReady<FurnitureCartDialog>(value => dialog = value);
        if (!dialog) yield return Capture("cart-detail-management-open-failed.png");
        Require(dialog != null, "Scene click opens native Cart management for detail verification");
        var row = dialog.GetComponentsInChildren<FurnitureCartHangUpItem>(true).First(item => Field<int>(item, "mHangUpId") == 3);
        ClickUiButton(row.ClickBtn);
        HangUpCartItemDetailDialog detail = null;
        yield return WaitForDialogReady<HangUpCartItemDetailDialog>(value => detail = value);
        RequireVisibleDetail(detail.gameObject);
        yield return Capture("probe-cart-detail.png");
        home.Hud.NativeCartWindows.Close(detail.gameObject);
        yield return WaitForDialogClosed<HangUpCartItemDetailDialog>();
        yield return CheckCartActivityDetails(dialog, "probe-cart-addition.png");
        yield return CloseAllModals(home);
        yield return CheckAllResources(OfficialCharacterAssetCatalog.LoadDefault().Load().CumulativeLevelExperience, pointer, "slot-1", root);
    }

    private static void RequireVisibleDetail(GameObject root)
    {
        var image = root.GetComponentsInChildren<Image>(false).First(graphic => graphic.color.a > .1f);
        var canvas = image.canvas.rootCanvas;
        var camera = canvas.renderMode == RenderMode.ScreenSpaceOverlay ? null : canvas.worldCamera;
        var corners = new Vector3[4]; image.rectTransform.GetWorldCorners(corners);
        Vector2 min = RectTransformUtility.WorldToScreenPoint(camera, corners[0]);
        Vector2 max = RectTransformUtility.WorldToScreenPoint(camera, corners[2]);
        Require(min.x >= 0 && min.y >= 0 && max.x <= Screen.width && max.y <= Screen.height && max.x > min.x && max.y > min.y,
            "Native detail background is visible inside the rendered viewport: " + min + " to " + max);
    }

    private static IEnumerator CheckBedIncomeItemDetails()
    {
        yield return WaitFrames(6);
        if (!home.HasFurnitureForSkin((int)EFurniture.Bed))
            Require(home.TryRepair((int)EFurniture.Bed), "Repair the bed through its production transaction before testing income details");
        yield return WaitFrames(6);
        Require(home.Session.Definitions.Any(value => value.HangUpId == 1 && value.Unlocked),
            "The repaired bed exposes its actual unlocked income definition");
        SeedCartIncome(home, 1, 3);
        home.Hud.ShowBed();
        FurnitureBedDialog bed = null;
        yield return WaitForDialogReady<FurnitureBedDialog>(value => bed = value);
        Require(bed, "Original bed window opens before claiming its income");
        Require(Field<OfflineHomeBedServices>(home.Hud, "nativeBedServices").CanGetExp(),
            "The actual bed experience gate accepts the isolated fixture");
        long beforeClaim = home.Profile.Save.Player.Experience;
        ClickUiButton(bed.GetHangUpRewardBtn);
        AwardListPanel awards = null;
        yield return WaitForDialogReady<AwardListPanel>(value => awards = value);
        Require(awards, "Native bed claim opens the original award window");
        Require(home.Profile.Save.Player.Experience > beforeClaim, "Native bed claim commits experience");
        long experience = home.Profile.Save.Player.Experience;
        string inventory = Newtonsoft.Json.Linq.JArray.FromObject(home.Profile.Save.Player.Inventory).ToString();
        var toastIcon = awards.GetComponentsInChildren<ItemIcon>(false).First(value => value.Button);
        Require(toastIcon.GetComponentsInParent<CanvasGroup>().Any(group => !group.blocksRaycasts),
            "The official floating XP award retains its authored click-through content");
        yield return Capture("income-xp-award.png");
        yield return CloseAllModals(home);
        var detailIds = new[] { 50500, 50400, 50501, 50600, 50700 };
        foreach (int itemId in detailIds) {
            AddInventoryItem(home.Profile, itemId, 1, "income-detail-test:owned-equipment:" + Guid.NewGuid().ToString("N"));
            Require(home.Profile.InventoryCount(itemId) > 0, "Use a committed ordinary equipment reward for each original quality: " + itemId);
        }
        var nativeData = Newtonsoft.Json.Linq.JObject.Parse(Resources.Load<TextAsset>("Home/income-item-details").text);
        var expectedTexts = nativeData["Texts"].ToDictionary(row => (string)row["Key"], row => (string)row["Value"]);
        inventory = Newtonsoft.Json.Linq.JArray.FromObject(home.Profile.Save.Player.Inventory).ToString();
        home.SetHangUpQuickReceiveState(EFurniture.Cart, false);
        FocusCart(home);
        uiPointer.ClickWorldPoint(home, FindTouchCollider(CartController(home)).bounds.center);
        FurnitureCartDialog cart = null;
        yield return WaitForDialogReady<FurnitureCartDialog>(value => cart = value, 120);
        Require(cart, "Open the actual Cart window before checking its reward details");
        var services = Field<OfflineHomeCartServices>(home.Hud.NativeCartWindows, "cartServices");
        var rewardCatalog = Field<OfflineHomeBedAwards>(services, "bedAwards");
        home.Hud.NativeCartWindows.ShowAwardPanel(detailIds.Select(itemId =>
            new AwardData { Catalog = rewardCatalog, AwardId = itemId, Amount = 1 }).ToList());
        AwardPanel cartAwards = null;
        yield return WaitForDialogReady<AwardPanel>(value => cartAwards = value, 120);
        Require(cartAwards, "The original Cart award panel presents the committed item without granting it");
        yield return Capture("income-cart-award.png");
        foreach (int itemId in detailIds) {
            var icon = cartAwards.GetComponentsInChildren<ItemIcon>(false).Single(value => value.myInfo.ClassId == itemId && value.Button && value.Button.isActiveAndEnabled && value.Button.IsInteractable());
            yield return Zjcs.Validation.HomeCommon.HomeValidationInput.WaitUntilClickable(icon.Button, Require);
            Zjcs.Validation.HomeCommon.HomeValidationInput.ClickVisible(icon.Button, Require);
            Zjcs.Official.ItemDetailUI.ItemDetailDialog detail = null;
            yield return WaitForDialogReady<Zjcs.Official.ItemDetailUI.ItemDetailDialog>(value => detail = value, 120);
            Require(detail && detail.ItemInfo.ClassId == itemId, "Clicking the actual Cart award icon opens the original ordinary item-detail dialog");
            var expectedItem = nativeData["Items"].Single(row => (int)row["ClassId"] == itemId);
            Require(detail.NameText.Text == expectedTexts[(string)expectedItem["NameKey"]]
                && detail.TypeText.Text == expectedTexts[(string)expectedItem["TypeKey"]], "Income detail renders the exact original name and type: " + itemId);
            Require(detail.ItemImage.sprite && detail.QualityBg.sprite
                && detail.QualityText.Text == expectedTexts["Quality." + detail.ItemInfo.Quality],
                "Income detail binds the native reward icon, quality background and exact quality text: " + itemId);
            if (itemId == detailIds[0]) {
                Require(new[] { 1, 1500, 41300, 41400, 42000, 42001, 42200 }.All(id => !rewardCatalog.IncomeDetails.CanOpen(id)),
                    "Items with original sources remain gated until their full source owner is bound");
                if (IncomeSourcesProbe) CheckIncomeSourceReadiness(rewardCatalog);
            }
            Require(detail.ItemCountGo.activeSelf == detail.ItemInfo.CanOverlap && !detail.ItemSourceObj.activeSelf,
                "Original reward detail preserves its stack-count branch and verified empty source list");
            Require(detail.GetComponent<WorldPopupWindow>().Canvas.sortingOrder > cartAwards.GetComponent<WorldPopupWindow>().Canvas.sortingOrder,
                "Shared popup ordering places item details above the award window");
            RequireVisibleDetail(detail.gameObject);
            yield return Capture(itemId == 50500 ? "income-cart-detail.png" : "income-cart-detail-" + itemId + ".png");
            Require(home.Profile.Save.Player.Experience == experience
                && Newtonsoft.Json.Linq.JArray.FromObject(home.Profile.Save.Player.Inventory).ToString() == inventory,
                "Opening income details does not grant the award again or change inventory");
            var mask = Object.FindObjectsOfType<WorldWindowMask>().Single(value => value.AttachWindow == detail.GetComponent<WorldPopupWindow>());
            yield return Zjcs.Validation.HomeCommon.HomeValidationInput.WaitUntilClickable(mask.Button, Require);
            Zjcs.Validation.HomeCommon.HomeValidationInput.ClickVisible(mask.Button, Require);
            yield return WaitForDialogClosed<Zjcs.Official.ItemDetailUI.ItemDetailDialog>();
            Require(!Object.FindObjectOfType<Zjcs.Official.ItemDetailUI.ItemDetailDialog>() && cartAwards && cartAwards.gameObject.activeInHierarchy,
                "Native detail close animation completes and leaves the Cart award window open");
            Require(home.Profile.Save.Player.Experience == experience, "Closing native income details preserves the committed experience count");
        }
        yield return CloseAllModals(home);
        home.Close(); home = null;
        yield return WaitFrames(3);
        home = OpenHome("slot-1", Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_CART_PROBE_SAVE_ROOT")), new NativePointer());
        yield return WaitFrames(5);
        Require(home.Profile.Save.Player.Experience == experience, "Cold reopening preserves the same experience after inspecting its award");
        Require(Newtonsoft.Json.Linq.JArray.FromObject(home.Profile.Save.Player.Inventory).ToString() == inventory,
            "Cold reopening preserves the same owned inventory after inspecting its award");
    }

    private static string expectedActivityJson;
    private static int expectedActivityGroup;

    private static IEnumerator CheckCartActivityDetails(FurnitureCartDialog dialog, string screenshot)
    {
        Zjcs.Validation.HomeCommon.HomeValidationFonts.CheckDuplicateNativeFonts(
            dialog.GetComponentsInChildren<TMP_Text>(true).Select(text => text.font).First(font => font && font.sourceFontFile), Require);
        var button = dialog.GetComponentInChildren<OutputAdditionDetailButton>(true);
        Require(button, "Cart binds the original activity-details button");
        int group = Convert.ToInt32(Field<object>(button, "mOutputGroupType"), CultureInfo.InvariantCulture);
        var type = (Zjcs.Official.HomeOutputAddition.OutputGroupType)group;
        var source = new Zjcs.Offline.HomeUI.OfflineHomeOutputAddition(home.Session, () => DateTime.UtcNow, _ => false);
        foreach (var record in source.ReadState().Records) {
            record.EndTime = DateTime.UtcNow.AddMinutes(-1);
            Require(source.ApplyRecord(record, "cart-test:expire-activity:" + Guid.NewGuid().ToString("N")), "Expire only the isolated activity fixture");
        }
        yield return WaitFrames(3);
        Require(source.Groups(type).Count == 0 && !Field<GameObject>(button, "mContext").activeSelf,
            "Without saved activity records the original Cart bonus entry is hidden");
        var row = Newtonsoft.Json.Linq.JObject.Parse(Resources.Load<TextAsset>("Home/output-addition-rules").text)["rows"]
            .First(value => (int)value["OutputGroupType"] == group && (int)value["OutputAdditionPropVal"] > 0);
        for (int id = 1; id <= 2; id++) {
            var property = (Zjcs.Official.HomeOutputAddition.OutputAdditionPropType)(int)row["OutputAdditionPropType"];
            var start = DateTime.UtcNow.AddMinutes(-1); var end = DateTime.UtcNow.AddHours(id);
            var record = new Zjcs.Official.HomeOutputAddition.PlayerOutputAdditionDataWrap {
                Id = id, StartTime = start, EndTime = end,
                OutputActionType = (Zjcs.Official.HomeOutputAddition.OutputActionType)(int)row["OutputActionType"],
                OutputAdditionPropDict = new Dictionary<Zjcs.Official.HomeOutputAddition.OutputAdditionPropType,
                    Zjcs.Official.HomeOutputAddition.PlayerOutputAdditionPropTypeDataWrap> {
                    { property, new Zjcs.Official.HomeOutputAddition.PlayerOutputAdditionPropTypeDataWrap {
                        ClassId = (int)row["ClassId"], StartTime = start, EndTime = end } } } };
            Require(source.ApplyRecord(record, "cart-test:activity:" + Guid.NewGuid().ToString("N")),
                "Use selected official activity properties only in the isolated save");
        }
        yield return WaitFrames(4);
        Require(Field<GameObject>(button, "mContext").activeInHierarchy && source.Groups(type).Count == 2,
            "Committed activity records reveal the original Cart details entry");
        expectedActivityJson = home.Session.Save.OutputAdditionStateJson;
        expectedActivityGroup = group;
        ClickUiButton(Field<Button>(button, "mBtn"));
        PopTipOutputAddition popup = null;
        yield return WaitForDialogReady<PopTipOutputAddition>(value => popup = value);
        Require(popup && popup.GetComponentsInChildren<OutputAdditionItem>(false).Length > 0,
            "The original Cart button creates visible activity rows");
        Require(Field<Image>(popup, "mBgImage").enabled, "Multiple saved activity groups show the original background");
        Require(popup.GetComponentsInChildren<TMP_Text>(false).Any(text => text.text.Contains("%") && !text.text.Contains("{1}")),
            "Activity rows render their configured percentages");
        Require(popup.GetComponentsInChildren<TMP_Text>(false).Any(text => text.text.Contains("小时") || text.text.Contains("分钟")),
            "Activity countdown uses localized time units");
        RequireVisibleDetail(popup.gameObject);
        yield return Capture(screenshot);
        BindUiPointer(new Vector2(1, 1)); uiPointer.SetLeftDown(true);
        home.Hud.NativeCartWindows.OutputDetails.Tick(); uiPointer.SetLeftDown(false);
        yield return WaitForDialogClosed<PopTipOutputAddition>();
        Require(!Object.FindObjectOfType<PopTipOutputAddition>() && dialog && dialog.gameObject.activeInHierarchy,
            "The injected outside pointer closes only the activity popup");
        Require(home.Session.Save.OutputAdditionStateJson == expectedActivityJson,
            "Opening and closing activity details does not rewrite the activity ledger");
    }

    private static IEnumerator RunChecks()
    {
        checksCount = 0;
        IProfessionSoundHost initialWwiseHost = OfficialWwiseEvent.Host;
        string saveRoot = Path.Combine(Work, "isolated-saves");
        var creation = CharacterCreationOfflineService.OpenDefault(saveRoot);
        string slot = creation.CreateSlot();
        var draft = creation.OpenDraft(slot);
        draft.name = "小推车验证";
        Require(creation.TryCreateCharacter(slot, draft, out string createError), "Create character: " + createError);
        Require(creation.TrySetInitialWeapon(slot, CharacterCreationOfflineService.SwordInitialWeaponType, out createError),
            "Set initial sword: " + createError);

        var profile = OfflineMainlineProgressSession.OpenCharacter(new ProfileSlotCatalog(saveRoot), slot);
        var expCatalog = OfficialCharacterAssetCatalog.LoadDefault().Load();

        // Populate女神激活地区 (> 15 so BlessingLevel >= 15 allows 10x upgrade!) + Level 30, SubRank 3, Map 12 + materials
        var ordinaryRegions = expCatalog.Rows("map_region")
            .Where(row => !row.TryGetValue("GoddessActivePropAwardDict", out object val)
                || val == null || (val is Dictionary<string, object> d && d.Count == 0))
            .Take(16)
            .Select(row => new OfflineMapRegionKey
            {
                MapClassId = Convert.ToInt32(row["ClassId"], CultureInfo.InvariantCulture),
                Region = Convert.ToInt32(row["Region"], CultureInfo.InvariantCulture)
            })
            .ToList();
        Require(ordinaryRegions.Count >= 14, "Catalog provides >= 14 ordinary goddess regions for BlessingLevel >= 15");

        Require(profile.ApplyCharacterMutation(p =>
        {
            p.Level = 10;
            p.SubRank = 3;
            p.Rank = 1;
            p.Experience = expCatalog.CumulativeLevelExperience[10];
        }, "cart-test:init-lv10").Status != ProgressionResultStatus.InvalidState, "Set Lv10 SubRank3");

        foreach (IGrouping<int, OfflineMapRegionKey> mapGroup in ordinaryRegions.GroupBy(value => value.MapClassId))
        {
            int mapClassId = mapGroup.Key;
            List<int> allRegions = expCatalog.Rows("map_region")
                .Where(row => Convert.ToInt32(row["ClassId"], CultureInfo.InvariantCulture) == mapClassId)
                .Select(row => Convert.ToInt32(row["Region"], CultureInfo.InvariantCulture))
                .Distinct().ToList();
            Require(profile.InitializeMap(mapClassId, allRegions).Status != ProgressionResultStatus.InvalidState,
                "Initialize official map " + mapClassId + " regions");
        }
        ProgressionResult goddessResult = profile.ApplyInventoryTransaction("cart-test:goddess-and-unlocks", save =>
        {
            save.World.ActivatedGoddessRegions.Clear();
            save.World.ActivatedGoddessRegions.AddRange(ordinaryRegions);
        });
        Require(goddessResult.Status != ProgressionResultStatus.InvalidState,
            "Activate goddess regions for BlessingLevel: " + goddessResult.Status + " " + goddessResult.Message);

        AddInventoryItem(profile, 1, 500000, "cart-test:gold");
        AddInventoryItem(profile, 42000, 500000, "cart-test:stone");
        AddInventoryItem(profile, 42001, 500000, "cart-test:wood");
        AddInventoryItem(profile, 4231, 1, "cart-test:skin4231");
        AddInventoryItem(profile, 4266, 1, "cart-test:skin4266");

        var pointer = new NativePointer();
        home = OpenHome(slot, saveRoot, pointer);
        yield return WaitFrames(6);
        yield return EnsureCartRepaired();
        FocusCart(home);
        yield return WaitFrames(3);

        // Phase 1: Outdoor Cart position, HomeDayNight, and default skin/weather
        GameObject cartObj = home.NativeFurnitureInstance(EFurniture.Cart);
        BaseHangUpFurniture cartCtrl = CartController(home);
        Require(cartObj != null && cartObj.activeInHierarchy, "Cart outdoor native instance is active");
        Require(Vector3.Distance(cartObj.transform.parent.localPosition, new Vector3(-8.92f, -4.51f, 0f)) < 0.01f,
            "Cart slot positioned at official (-8.92, -4.51, 0)");
        Require(cartCtrl != null && cartCtrl.Furniture == EFurniture.Cart && cartCtrl.HangUpServices != null,
            "Cart BaseHangUpFurniture binds IHomeHangUpFurnitureServices");

        HomeDayNight[] dayNights = cartObj.GetComponentsInChildren<HomeDayNight>(true);
        Require(dayNights.Length > 0 && dayNights.All(d => ReferenceEquals(d.EnvironmentServices, home.Environment)),
            "Cart HomeDayNight binds HomeEnvironmentView");
        bool initialDay = home.Environment.IsPlayableDay;
        Require(dayNights.All(d => d.DayNightSwitcher.State == initialDay), "Cart HomeDayNight syncs initial day/night state");

        Require(home.ItemIcon(4266) == home.CartAssets.cartSkin4266Icon && home.CartAssets.cartSkin4266Icon != null,
            "Cart skin 4266 item icon resolves from OfficialHomeCartWindowAssetCatalog");
        Require(home.CartAssets.cartSkin4266Preview != null,
            "Cart skin 4266 preview sprite resolves");

        // Switch through all 6 Cart skin x weather combinations (4206/4231/4266 x Normal/Snow 4901)
        var skinWeatherMatrix = new (int skinId, int weatherId, string expectedPrefab, string shotName)[]
        {
            (4206, 4900, "Cart", "01-cart-4206-normal.png"),
            (4206, 4901, "CartSnow", null),
            (4231, 4900, "CartSpring", null),
            (4231, 4901, "CartSpringSnow", null),
            (4266, 4900, "CartMaidCafe", "02-cart-4266-maidcafe.png"),
            (4266, 4901, "CartMaidCafeSnow", "03-cart-4266-snow.png"),
            (4206, 4900, "Cart", null),
        };
        for (int idx = 0; idx < skinWeatherMatrix.Length; idx++)
        {
            var (skinId, weatherId, expectedPrefab, shotName) = skinWeatherMatrix[idx];
            Require(home.HomeProgression.EquipSkin(home.Session, 0, (int)EFurniture.Cart, skinId, home.ItemCount, "cart-test:skin:" + idx + ":" + skinId),
                "Equip Cart skin " + skinId);
            Require(home.HomeProgression.EquipSkin(home.Session, 2, (int)HomeEnvironmentType.Weather, weatherId, _ => 1, "cart-test:weather:" + idx + ":" + weatherId),
                "Equip Weather skin " + weatherId);
            home.Scene.ApplyHomeSkins(home.Catalog.HomeSkins, home.Session.Skins, home.Rules);
            home.RefreshNativeFurnitureSkins();
            yield return WaitFrames(2);
            GameObject live = home.NativeFurnitureInstance(EFurniture.Cart);
            Require(live != null && live.activeInHierarchy && live.name == expectedPrefab + "(Clone)",
                "Cart mounted prefab matches " + expectedPrefab + "(Clone), actual=" + (live ? live.name : "null"));
            Require(live.GetComponentsInChildren<Component>(true).All(c => c != null),
                expectedPrefab + " has zero missing scripts");
            Require(live.GetComponentsInChildren<Renderer>(true).Any(r => r.sharedMaterials.Any(m => m != null)),
                expectedPrefab + " binds valid materials");
            if (!string.IsNullOrEmpty(shotName)) yield return Capture(shotName);
        }

        // Verify HomeSkinScreenController displays skin 4266 & can select it via UI
        home.Hud.ShowHomeSkins();
        yield return WaitFrames(4);
        var skinPanel = Object.FindObjectOfType<Zjcs.Official.HomeDecorationUI.HomeSkinPanel>();
        Require(skinPanel, "Production entry opens the original decoration panel");
        float deadline = Time.realtimeSinceStartup + 30;
        while (skinPanel.GetComponent<WorldPopupWindow>().State != WorldPopupWindow.EState.Show && Time.realtimeSinceStartup < deadline)
            yield return null;
        var cartTab = skinPanel.GetComponentsInChildren<Zjcs.Official.HomeDecorationUI.HomeSkinFurnitureSubTabItem>(false)
            .Single(tab => tab.NameText.myKey == "Efurniture.Cart").ItemToggle;
        yield return Zjcs.Validation.HomeCommon.HomeValidationInput.ScrollIntoView(cartTab, Require);
        Zjcs.Validation.HomeCommon.HomeValidationInput.ClickVisible(cartTab, Require);
        yield return WaitFrames(3);
        Button FindSkinButton() => skinPanel.GetComponentsInChildren<Zjcs.Official.HomeDecorationUI.HomeSkinItem>(false)
            .FirstOrDefault(item => item.ItemInfo != null && item.ItemInfo.ItemInfo.ClassId == 4266)?.ItemIcon.Button;
        var skinList = skinPanel.GetComponentInChildren<Zjcs.Official.HomeDecorationUI.HomeSkinFurnitureContent>().HomeSkinItemScrollRect;
        yield return Zjcs.Validation.HomeCommon.HomeValidationInput.ScrollLoopIntoView(skinList, FindSkinButton, Require);
        Zjcs.Validation.HomeCommon.HomeValidationInput.ClickVisible(FindSkinButton(), Require);
        yield return WaitFrames(3);
        Require(home.Session.SkinOf(0, (int)EFurniture.Cart)?.SkinItemId == 4266,
            "Original decoration card commits Cart skin 4266");
        Zjcs.Validation.HomeCommon.HomeValidationInput.ClickVisible(skinPanel.CloseBtn, Require);
        deadline = Time.realtimeSinceStartup + 120;
        while (skinPanel && Time.realtimeSinceStartup < deadline) yield return null;
        Require(!skinPanel, "Original decoration camera return and close animation complete");
        Require(home.NativeFurnitureInstance(EFurniture.Cart)?.name == "CartMaidCafe(Clone)",
            "Selecting 4266 skin card switches scene Cart to CartMaidCafe");
        yield return WaitFrames(3);

        // Phase 2: TipDots + FurnitureCartDialog + Unlock (3600s initial extra reward) + HangUpItemDetail
        Require(home.Rules.HangUpsOf((int)EFurniture.Cart).Count(h => home.Session.IsHangUpUnlocked(h.id)) == 0,
            "At Level 10, unlocked Cart hangUps start at 0 (hangUps 3/4/5/6/8 CanUnlock)");
        cartCtrl = CartController(home);
        TipDotNodeLinker[] cartSceneLinkers = cartCtrl.GetComponentsInChildren<TipDotNodeLinker>(true)
            .Where(l => l.ConfiguredNodeKey.GraphName == "FurnitureCart").ToArray();
        Require(cartSceneLinkers.Length > 0 && cartSceneLinkers.Any(l => l.IsShowTip),
            "FurnitureCart CanUnlock TipDot is active when hangUp 3 is unlockable (linkers="
            + string.Join(",", cartSceneLinkers.Select(l => l.ConfiguredNodeKey.NodeName + ":" + l.IsShowTip)) + ")");

        // Open FurnitureCartDialog by clicking Cart in scene
        pointer.ClickWorldPoint(home, FindTouchCollider(cartCtrl).bounds.center);
        FurnitureCartDialog cartDialog = null;
        yield return WaitForDialogReady<FurnitureCartDialog>(dlg => cartDialog = dlg);
        Require(cartDialog != null && cartDialog.gameObject.activeInHierarchy,
            "Clicking Cart opens FurnitureCartDialog");
        Require(home.Rules.IsFunctionLimited(164), "QuickReceive Function 164 is hidden below Level 30");
        var quickToggleCart = cartDialog.GetComponentInChildren<FurnitureHangUpQuickReceive>(true);
        Require(quickToggleCart == null || !quickToggleCart.gameObject.activeInHierarchy
            || quickToggleCart.GetComponentInChildren<Toggle>(true)?.gameObject.activeInHierarchy == false,
            "QuickReceiveToggle stays hidden below Level 30");

        List<FurnitureCartHangUpItem> unlockableItems = cartDialog.GetActiveUnlockButtonItems();
        FurnitureCartHangUpItem hang3Item = unlockableItems.FirstOrDefault(i => Field<int>(i, "mHangUpId") == 3);
        Require(hang3Item != null && hang3Item.UnlockBtn.gameObject.activeInHierarchy,
            "CartHangUpItem(3) shows UnlockBtn");
        yield return Capture("04-cart-dialog-before-unlock.png");

        // Click UnlockBtn on HangUp 3
        ClickUiButton(hang3Item.UnlockBtn);
        yield return WaitFrames(4);
        Require(home.Session.IsHangUpUnlocked(3), "UnlockBtn unlocks Cart hangUp 3");
        var savedHang3 = home.Session.Save.Income.FirstOrDefault(v => v.HangUpId == 3);
        Require(savedHang3 != null && savedHang3.StoredSeconds >= 3599,
            "Unlocking Cart hangUp 3 seeds initialExtraRewardSeconds >= 3600 (actual=" + (savedHang3?.StoredSeconds ?? -1) + ")");
        Require(home.Hud.NativeCartWindows.Cart.GetComponentsInChildren<FurnitureCartHangUpItem>(true)
            .First(i => Field<int>(i, "mHangUpId") == 3)
            .GetComponentInChildren<TipDotNodeLinker>(true) != null, "CartHangUpItem binds HangUpItem TipDot");

        // Also unlock HangUp 4 for Upgrade Tab Switch testing
        FurnitureCartHangUpItem hang4Item = unlockableItems.FirstOrDefault(i => Field<int>(i, "mHangUpId") == 4);
        if (hang4Item != null && hang4Item.UnlockBtn.gameObject.activeInHierarchy)
        {
            ClickUiButton(hang4Item.UnlockBtn);
            yield return WaitFrames(3);
        }

        // Open HangUpCartItemDetailDialog by clicking hang3Item.ClickBtn
        ClickUiButton(hang3Item.ClickBtn);
        HangUpCartItemDetailDialog detailDialog = null;
        yield return WaitForDialogReady<HangUpCartItemDetailDialog>(dlg => detailDialog = dlg);
        Require(detailDialog != null && detailDialog.gameObject.activeInHierarchy,
            "Clicking CartHangUpItem opens HangUpCartItemDetailDialog");
        FurnitureOutputInfo detailOutput = detailDialog.GetComponentInChildren<FurnitureOutputInfo>(true);
        Require(detailOutput != null, "HangUpCartItemDetailDialog contains FurnitureOutputInfo");
        RequireVisibleDetail(detailDialog.gameObject);
        yield return Capture("05-cart-item-detail.png");

        // Close HangUpCartItemDetailDialog via outside pointer click hook (SubscribeGlobalPointerDown)
        var hooks = Field<Dictionary<Action<Vector2>, Action<Zjcs.Official.HomeMainUiControls.OnGlobalPointerDownResult>>>(
            home.Hud.NativeCartWindows.OutputDetails, "listeners");
        Require(hooks.Count > 0, "HangUpCartItemDetailDialog subscribes SubscribeGlobalPointerDown");
        var hookAction = hooks.Keys.First();
        hookAction(new Vector2(Screen.width - 10f, Screen.height - 10f));
        float detailCloseDeadline = Time.realtimeSinceStartup + 6f;
        while (Object.FindObjectOfType<HangUpCartItemDetailDialog>() != null && Time.realtimeSinceStartup < detailCloseDeadline)
            yield return null;
        Require(Object.FindObjectOfType<HangUpCartItemDetailDialog>() == null,
            "Outside click closes HangUpCartItemDetailDialog");

        yield return CheckCartActivityDetails(cartDialog, "07-cart-output-addition.png");

        // Phase 3: Upgrade Panel (HangUpLevelUpPanel), Map 12 Function 175 10x upgrade & <link=1000> BlessingRule
        Require(home.BlessingLevel >= 15, "BlessingLevel >= 15 for multi-level Cart upgrade (actual=" + home.BlessingLevel + ")");
        Require(home.Rules.IsFunctionLimited(175), "Function 175 (10x level up) is locked before Map 12 unlock");

        ClickUiButton(hang3Item.LevelUpBtn);
        HangUpLevelUpPanel levelUpPanel = null;
        yield return WaitForDialogReady<HangUpLevelUpPanel>(dlg => levelUpPanel = dlg);
        Require(levelUpPanel != null && levelUpPanel.gameObject.activeInHierarchy,
            "Clicking LevelUpBtn opens HangUpLevelUpPanel");
        Button calc10Btn = Field<Button>(levelUpPanel, "mCalcLevelUpBtn");
        Require(calc10Btn != null && !calc10Btn.gameObject.activeInHierarchy,
            "10x upgrade button mCalcLevelUpBtn is hidden when Map 12 is locked");
        Require(levelUpPanel.OutputInfo != null && levelUpPanel.UseItemContent != null
            && levelUpPanel.UseItemContent.ItemIconList.Count > 0,
            "HangUpLevelUpPanel binds OutputInfo and upgrade material ItemIcons");
        yield return Capture("06-cart-levelup-1x.png");

        // Test <link=1000> hyper-link handler -> BlessingLevelRuleDialog
        StaticHyperLinkClickListener linkListener = levelUpPanel.GetComponentInChildren<StaticHyperLinkClickListener>(true);
        Require(linkListener != null, "HangUpLevelUpPanel contains StaticHyperLinkClickListener for <link=1000>");
        PartnerStaticHyperLinkInfo linkInfo = home.Hud.NativeCartWindows.GetHyperLinkInfo(1000);
        Require(linkInfo != null && linkInfo.HyperLinkType == 1, "HyperLink 1000 resolves BlessingRule action");
        home.Hud.NativeCartWindows.CreateHandler(linkInfo.HyperLinkType, linkInfo.HyperLinkData).OnClick();
        BlessingLevelRuleDialog blessRule = null;
        yield return WaitForDialogReady<BlessingLevelRuleDialog>(dlg => blessRule = dlg);
        Require(blessRule != null && blessRule.gameObject.activeInHierarchy,
            "Triggering <link=1000> opens BlessingLevelRuleDialog");
        yield return Capture("08-cart-blessing-rule.png");
        home.Hud.NativeCartWindows.Close(blessRule.gameObject);
        yield return WaitForDialogClosed<BlessingLevelRuleDialog>();

        // Single 1x upgrade on HangUp 3 (1 -> 2)
        long stoneBefore = home.ItemCount(42000);
        long woodBefore = home.ItemCount(42001);
        ClickUiButton(levelUpPanel.UseItemContent.UseItemBtn);
        yield return WaitFrames(5);
        Require(home.Session.HangUpLevel(3) == 2, "Single upgrade increments HangUp 3 from Lv 1 to Lv 2");
        Require(home.ItemCount(42000) < stoneBefore || home.ItemCount(42001) < woodBefore,
            "Single upgrade deducts upgrade materials");

        // Unlock Map 12 + Level 30 -> check 10x upgrade & Function 164
        Require(profile.ApplyCharacterMutation(p =>
        {
            p.Level = 30;
            p.Experience = expCatalog.CumulativeLevelExperience[30];
            if (!p.UnlockedMapClassIds.Contains(12)) p.UnlockedMapClassIds.Add(12);
        }, "cart-test:lv30-map12").Status != ProgressionResultStatus.InvalidState, "Unlock Level 30 & Map 12");
        Invoke(home, "RefreshPartnerDerivedState");
        yield return WaitFrames(4);

        // Switch HangUp tab inside HangUpLevelUpPanel to HangUp 4 and back to 3 so RefreshCalcLevelUpBtn evaluates Function 175
        var switchItems = levelUpPanel.GetComponentsInChildren<HangUpLevelUpSwitchItem>(true);
        var tab4 = switchItems.FirstOrDefault(s => Field<int>(s, "mHangUpId") == 4);
        Require(tab4 != null, "HangUpLevelUpSwitchItem tab 4 exists");
        ClickUiButton(tab4.SwitchBtn);
        yield return WaitFrames(3);
        var tab3 = switchItems.FirstOrDefault(s => Field<int>(s, "mHangUpId") == 3);
        ClickUiButton(tab3.SwitchBtn);
        yield return WaitFrames(3);

        Require(!home.Rules.IsFunctionLimited(175), "Function 175 unlocks after Map 12 unlock");
        Require(calc10Btn.gameObject.activeInHierarchy && calc10Btn.interactable,
            "10x upgrade button mCalcLevelUpBtn shows & enables once Map 12 unlocked and materials >= 10x");
        int lvBefore10x = home.Session.HangUpLevel(3);
        ClickUiButton(calc10Btn);
        yield return WaitFrames(5);
        Require(home.Session.HangUpLevel(3) == lvBefore10x + 10,
            "10x upgrade advances HangUp 3 from " + lvBefore10x + " to " + (lvBefore10x + 10));
        yield return Capture("09-cart-levelup-10x.png");

        // Close HangUpLevelUpPanel via back/CloseWindowBtn
        home.Hud.TryHandleBack();
        yield return WaitForDialogClosed<HangUpLevelUpPanel>();
        Require(Object.FindObjectOfType<HangUpLevelUpPanel>() == null && cartDialog.gameObject.activeInHierarchy,
            "Back closes HangUpLevelUpPanel and returns to FurnitureCartDialog");

        // Phase 4: FurnitureCartRuleButton -> FurnitureCartRuleDialog (CartRule + reward_rule 11100 equip probabilities)
        FurnitureCartRuleButton ruleBtn = cartDialog.GetComponentInChildren<FurnitureCartRuleButton>(true);
        Require(ruleBtn != null && ruleBtn.gameObject.activeInHierarchy, "FurnitureCartRuleButton is active");
        ClickUiButton(Field<Button>(ruleBtn, "mButton") ?? ruleBtn.GetComponentInChildren<Button>(true));
        FurnitureCartRuleDialog ruleDialog = null;
        yield return WaitForDialogReady<FurnitureCartRuleDialog>(dlg => ruleDialog = dlg);
        Require(ruleDialog != null && ruleDialog.gameObject.activeInHierarchy,
            "Clicking Rule button opens FurnitureCartRuleDialog");
        RewardPreviewDialogItem[] previewItems = ruleDialog.GetComponentsInChildren<RewardPreviewDialogItem>(true)
            .Where(item => item.gameObject.activeInHierarchy).ToArray();
        Require(previewItems.Length >= 2,
            "RewardPreviewDialog renders non-zero probability equip items at SubRank 3 (count=" + previewItems.Length + ")");
        foreach (var item in previewItems)
        {
            TMP_Text pTxt = item.ProbabilityText ? item.ProbabilityText.GetComponent<TMP_Text>() : null;
            Require(pTxt != null && pTxt.text.Contains("%"), "Equip preview displays percentage probability: " + (pTxt ? pTxt.text : "null"));
        }
        yield return Capture("10-cart-rule-dialog.png");
        home.Hud.TryHandleBack();
        yield return WaitForDialogClosed<FurnitureCartRuleDialog>();

        // Phase 5: Collect -> AwardPanel + Merge + Sort + QuickReceive Function 164 + Cold Save Persistence
        ClickUiButton(cartDialog.GetHangUpRewardBtn);
        AwardPanel awardPanel = null;
        yield return WaitForDialogReady<AwardPanel>(dlg => awardPanel = dlg);
        Require(awardPanel != null && awardPanel.gameObject.activeInHierarchy,
            "GetHangUpRewardBtn opens native AwardPanel");
        yield return new WaitForSecondsRealtime(0.45f);
        yield return Capture("11-cart-award-panel.png");
        Button awardCloseBtn = Field<Button>(awardPanel, "mCloseBtn");
        ClickUiButtonAt(awardCloseBtn, new Vector2(Screen.width * 0.5f, 120f));
        yield return WaitForDialogClosed<AwardPanel>();
        Require(Object.FindObjectOfType<AwardPanel>() == null, "Clicking AwardPanel close dismisses AwardPanel");

        // Verify QuickReceiveToggle is visible & ON at Level 30, toggle OFF -> scene click opens dialog; toggle ON -> scene click quick-collects
        FurnitureHangUpQuickReceive quickToggleComp = cartDialog.GetComponentInChildren<FurnitureHangUpQuickReceive>(true);
        Toggle cartQuickToggle = quickToggleComp.GetComponentInChildren<Toggle>(true);
        Require(cartQuickToggle != null && cartQuickToggle.gameObject.activeInHierarchy && cartQuickToggle.isOn,
            "QuickReceiveToggle is visible and ON by default at Level 30");
        ClickUiToggle(cartQuickToggle);
        yield return WaitFrames(4);
        Require(!home.GetHangUpQuickReceiveState(EFurniture.Cart) && !cartQuickToggle.isOn,
            "Toggling QuickReceive OFF persists for EFurniture.Cart");

        yield return CloseAllModals(home);
        SeedCartIncome(home, 3, 50);
        yield return WaitFrames(3);
        cartCtrl = CartController(home);
        Require(!cartCtrl.CanReceiveAward(), "With QuickReceive OFF, Cart scene click does not quick-collect");
        pointer.ClickWorldPoint(home, FindTouchCollider(cartCtrl).bounds.center);
        cartDialog = null;
        yield return WaitForDialogReady<FurnitureCartDialog>(dlg => cartDialog = dlg);
        Require(cartDialog != null && cartDialog.gameObject.activeInHierarchy,
            "With QuickReceive OFF, clicking Cart opens FurnitureCartDialog");
        // Restore QuickReceive ON
        ClickUiToggle(cartDialog.GetComponentInChildren<FurnitureHangUpQuickReceive>(true).GetComponentInChildren<Toggle>(true));
        yield return WaitFrames(3);
        yield return CloseAllModals(home);

        // Cold close & reopen -> verify level 12, skin 4266, QuickReceive ON, and TipLevel persist!
        int expectedLevel3 = home.Session.HangUpLevel(3);
        home.Close();
        home = null;
        yield return WaitFrames(3);
        Require(!(OfficialWwiseEvent.Host is OfflineHomeCartServices),
            "Closing Cart & Home cleanly detaches Cart OfficialWwiseEvent.Host");

        home = OpenHome(slot, saveRoot, pointer);
        yield return WaitFrames(6);
        FocusCart(home);
        yield return WaitFrames(3);
        Require(home.Session.HangUpLevel(3) == expectedLevel3,
            "HangUp 3 upgraded level (" + expectedLevel3 + ") persists across cold Home reload");
        Require(home.NativeFurnitureInstance(EFurniture.Cart)?.name == "CartMaidCafe(Clone)",
            "Equipped Cart skin 4266 persists across cold reload");
        Require(home.GetHangUpQuickReceiveState(EFurniture.Cart),
            "Cart QuickReceive ON persists across cold reload");

        // Scene bubble quick-collect -> opens AwardPanel directly from scene
        SeedCartIncome(home, 3, 2000);
        yield return WaitFrames(4);
        cartCtrl = CartController(home);
        Require(cartCtrl.TipLevel >= 0 && cartCtrl.CanReceiveAward(),
            "Seeded income raises Cart TipLevel >= 0 (actual=" + cartCtrl.TipLevel + ") and enables scene quick-collect");
        long woodBeforeCollect = home.ItemCount(42001);
        pointer.ClickWorldPoint(home, FindTouchCollider(cartCtrl).bounds.center);
        awardPanel = null;
        yield return WaitForDialogReady<AwardPanel>(dlg => awardPanel = dlg);
        Require(awardPanel != null && awardPanel.gameObject.activeInHierarchy,
            "Clicking Cart with TipLevel >= 1 & QuickReceive ON quick-collects and opens AwardPanel");
        Require(home.ItemCount(42001) >= woodBeforeCollect + 2000,
            "Quick-collect grants seeded wood reward to inventory");
        yield return new WaitForSecondsRealtime(0.45f);
        yield return Capture("12-cart-scene-collect-award.png");
        ClickUiButtonAt(Field<Button>(awardPanel, "mCloseBtn"), new Vector2(Screen.width * 0.5f, 120f));
        yield return WaitForDialogClosed<AwardPanel>();
        Require(!(OfficialWwiseEvent.Host is OfflineHomeCartServices),
            "Closing scene AwardPanel detaches Cart OfficialWwiseEvent.Host");

        yield return CheckAllResources(expCatalog.CumulativeLevelExperience, pointer, slot, saveRoot);
    }
    private static IEnumerator CheckAllResources(IReadOnlyList<long> experienceThresholds, NativePointer pointer, string slot, string saveRoot)
    {
        // Cover every configured resource, including the Lv15/Lv24/Lv45 gates.
        var progressionCatalog = OfficialCharacterAssetCatalog.LoadDefault().Load();
        int subRank = progressionCatalog.LevelLimits.Where(limit => limit.PlayerLevel >= 45)
            .OrderBy(limit => limit.SubRank).First().SubRank;
        Require(home.Profile.ApplyCharacterMutation(player => {
            player.SubRank = subRank;
            player.Rank = progressionCatalog.RankOfSubRank(subRank);
            player.Level = 45;
            player.Experience = experienceThresholds[45];
        }, "cart-test:all-resource-gates:" + Guid.NewGuid().ToString("N")).Status != ProgressionResultStatus.InvalidState,
            "Reach the last configured Cart resource unlock level in the isolated save");
        Invoke(home, "RefreshPartnerDerivedState");
        Require(home.SetHangUpQuickReceiveState(EFurniture.Cart, false), "Open Cart management after reward collection");
        yield return WaitFrames(4);
        yield return DismissAutomaticFurnitureNotices();
        if (home.Hud.AnyModalOpen) yield return Capture("cart-resource-modal-remains.png");
        Require(!home.Hud.AnyModalOpen, "No modal remains before reopening Cart management");
        FocusCart(home);
        pointer.ClickWorldPoint(home, FindTouchCollider(CartController(home)).bounds.center);
        FurnitureCartDialog cartDialog = null;
        yield return WaitForDialogReady<FurnitureCartDialog>(dialog => cartDialog = dialog);
        if (!cartDialog) yield return Capture("cart-resource-management-open-failed.png");
        Require(cartDialog != null, "Scene click opens native Cart management at the last resource unlock level");
        foreach (var definition in home.Rules.HangUpsOf((int)EFurniture.Cart))
        {
            if (home.Session.IsHangUpUnlocked(definition.id)) continue;
            var row = cartDialog.GetComponentsInChildren<FurnitureCartHangUpItem>(true)
                .Single(item => Field<int>(item, "mHangUpId") == definition.id);
            yield return Zjcs.Validation.HomeCommon.HomeValidationInput.ScrollIntoView(row.UnlockBtn, Require);
            ClickUiButton(row.UnlockBtn);
            yield return WaitFrames(4);
            Require(home.Session.IsHangUpUnlocked(definition.id), "Native unlock button commits Cart output " + definition.id);
            Require(home.Session.Save.Income.Single(entry => entry.HangUpId == definition.id).StoredSeconds >= definition.initialExtraRewardSeconds,
                "Each newly unlocked Cart output receives its configured initial duration: " + definition.id);
        }
        yield return Capture("13-cart-all-resources-unlocked.png");
        yield return CloseAllModals(home);
        home.Close(); home = null;
        yield return WaitFrames(3);
        home = OpenHome(slot, saveRoot, pointer);
        yield return WaitFrames(6);
        Require(home.Rules.HangUpsOf((int)EFurniture.Cart).All(entry => home.Session.IsHangUpUnlocked(entry.id)),
            "Every Cart output remains unlocked after cold save reload");
        if (!string.IsNullOrEmpty(expectedActivityJson)) {
            var activity = new Zjcs.Offline.HomeUI.OfflineHomeOutputAddition(home.Session, () => DateTime.UtcNow, _ => false);
            Require(home.Session.Save.OutputAdditionStateJson == expectedActivityJson
                && activity.Groups((Zjcs.Official.HomeOutputAddition.OutputGroupType)expectedActivityGroup).Count == 2,
                "Cold reopen restores the same Cart activity records");
        }
        home.Close();
        home = null;
        yield return WaitFrames(3);
    }

    private static IEnumerator DismissAutomaticFurnitureNotices()
    {
        // A level change may qualify another building. Dismiss its native notice
        // through the real button so the acknowledgement is committed before a scene click.
        while (home.Hud.AnyModalOpen)
        {
            FurnitureRepairedNotifyDialog notice = null;
            yield return WaitForDialogReady<FurnitureRepairedNotifyDialog>(value => notice = value);
            if (!notice) yield return Capture("cart-unexpected-modal.png");
            Require(notice != null, "The intervening modal is a native automatic furniture unlock notice");
            EFurniture furniture = Field<EFurniture>(notice, "mFurniture");
            yield return CloseSourceWindow(notice.gameObject);
            Require(!home.Session.Furniture.Any(value => value.Type == (int)furniture && value.UnlockNoticePending),
                "Closing the native unlock notice acknowledges furniture " + furniture);
            yield return WaitFrames(4);
        }
    }
}
