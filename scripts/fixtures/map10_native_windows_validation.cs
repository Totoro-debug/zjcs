using System;
using System.Collections;
using System.IO;
using System.Linq;
using System.Threading;
using Cysharp.Threading.Tasks;
using Newtonsoft.Json.Linq;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.Story;
using Zjcs.Official.StoryUiEnvironment;
using Zjcs.Official.WindowContainers;
using Zjcs.Official.WindowOperations;
using Zjcs.Official.World.Map13MiniMapWindows;
using Zjcs.Presentation.World;
using System.Reflection;
using Zjcs.Offline.World.NativeCamera;
using WindowLifeType = Zjcs.Official.WindowOperations.WindowLifeType;

public static class Map10NativeWindowsValidation
{
    static WindowManager applicationManager;
    static object Read(object owner, string name) => owner.GetType().GetField(name,
        BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic).GetValue(owner);
    static object Call(object owner, string name) => owner.GetType().GetMethod(name,
        BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic).Invoke(owner, null);
    static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); }
    public static IEnumerator Check() => Verify().ToCoroutine();
    public static IEnumerator CheckEntry(OfficialMainlineMapRuntime runtime)
    {
        var ui = (OfficialWorldUiRenderer)Read(Read(runtime, "hud"), "ui");
        Require(ui.NativeWindows != null, "The real island owns an original native scene window container");
        var manager = ui.NativeWindows.Manager;
        Require(applicationManager == null || ReferenceEquals(applicationManager, manager), "Map reopen preserves the one application window manager");
        applicationManager = manager;
        float deadline = Time.realtimeSinceStartup + 15;
        while (!ui.NativeWindows.Find("Story/TalkDialog")
            || manager.GetWindow("TalkDialog").State != PopupWindow.EState.Show
            || (bool)Read(runtime, "dialogueContentSwitchWaiting"))
        {
            Require(Time.realtimeSinceStartup < deadline, "Wait for the actual queued dialogue and its authored show/content animations");
            yield return null;
        }
        var talk = manager.GetWindow("TalkDialog");
        Require(ui.NativeWindows.SceneUi.MainCanvasGroup.transform == ui.Find("WorldCanvas", "/WorldCanvas").transform.Find("Content/Content")
            && ui.NativeWindows.SceneUi.MainCanvasGroup.alpha == 0 && talk.gameObject.activeInHierarchy
            && talk.GetComponentInParent<WindowContainer>().isActiveAndEnabled,
            "Actual source dialogue hides the WorldUIRoot group while its original popup container stays active");
        Require(talk.WindowPath == "Story/TalkDialog" && talk.WindowType == WindowType.Dialog
            && talk.GetComponent<Zjcs.Official.WorldUI.WorldPopupWindow>().enabled == false,
            "The real current dialogue uses the original PopupWindow lifecycle");
        Require(!(bool)Call(runtime, "AreStoryWindowsClosed"), "The live story predicate is false while the actual dialogue is in its container");
        var wait = (IEnumerator)Call(runtime, "WaitForNativeStoryWindows");
        Require(wait.MoveNext(), "The live story wait blocks on the actual open window");
        ((IDisposable)wait).Dispose();
        yield return null;
        Debug.Log("MAP10_NATIVE_SCENE_WINDOW_ENTRY_PASSED");
    }
    public static IEnumerator CheckAfterStory(OfficialMainlineMapRuntime runtime)
    {
        var ui = (OfficialWorldUiRenderer)Read(Read(runtime, "hud"), "ui");
        Require((bool)Call(runtime, "AreStoryWindowsClosed"), "Finished island dialogue releases its original container membership");
        var camera = ((OfflineWorldCameraSession)Read(runtime, "nativeWorldCamera")).Rig.Camera;
        int originalMask = camera.cullingMask;
        bool cancelled = false, closed = false;
        var nativeUi = runtime.GetType().GetProperty("NativeUi", BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic).GetValue(runtime);
        string Text(string key) => (string)nativeUi.GetType().GetMethod("Text").Invoke(nativeUi, new object[] { key });
        var operation = ui.NativeWindows.OpenPrefab("CostItemConfirmDialog", window =>
        {
            var view = window.GetComponent<Zjcs.Official.WorldUI.WorldCostItemConfirmDialog>();
            view.Init(Text("confirmation"), string.Format(Text("common_format_args1"), 0), Text("confirm"), Text("cancel"), "0",
                Resources.Load<OfficialMap11UiAssets>("Map10/UI/DynamicItems").Item(2), true,
                null, () => cancelled = true, () => closed = true);
        });
        float deadline = Time.realtimeSinceStartup + 10;
        while (!operation.IsDone || operation.PopupWindow.State != PopupWindow.EState.Show)
        {
            Require(Time.realtimeSinceStartup < deadline, "Open the actual native scene blur dialog");
            yield return null;
        }
        Require(camera.cullingMask != originalMask, "Original native fullscreen window events suppress the actual world camera");
        Require(operation.PopupWindow.Canvas.sortingOrder > ui.Find("WorldCanvas", "/WorldCanvas").GetComponent<Canvas>().sortingOrder,
            "The original modal and its mask draw above the actual world HUD");
        yield return new WaitForEndOfFrame();
        ScreenCapture.CaptureScreenshot(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "map10-native-scene-confirm.png"));
        yield return new WaitForEndOfFrame();
        var wait = (IEnumerator)Call(runtime, "WaitForNativeStoryWindows");
        Require(wait.MoveNext(), "The real story wait blocks on the native blur dialog");
        var legacy = operation.GameObject.GetComponent<Zjcs.Official.WorldUI.WorldPopupWindow>();
        Require(legacy.HasNativeDriver && legacy.State == Zjcs.Official.WorldUI.WorldPopupWindow.EState.Show
            && legacy.Pause() && operation.PopupWindow.IsPause && legacy.Resume() && !operation.PopupWindow.IsPause,
            "Existing typed UI delegates state and pause/resume to the one original popup owner");
        operation.GameObject.GetComponent<Zjcs.Official.WorldUI.WorldCostItemConfirmDialog>().CancelBtn.onClick.Invoke();
        Require(cancelled, "The actual source dialog cancel button invokes its bound callback");
        Require(camera.cullingMask == originalMask, "Original native closing immediately restores the actual world camera");
        deadline = Time.realtimeSinceStartup + 5;
        while (wait.MoveNext()) { Require(Time.realtimeSinceStartup < deadline, "The real wait resumes after original closure"); yield return wait.Current; }
        ((IDisposable)wait).Dispose();
        deadline = Time.realtimeSinceStartup + 5;
        while (!closed) { Require(Time.realtimeSinceStartup < deadline, "The native hide animation invokes the original typed close callback"); yield return null; }
        Debug.Log("MAP10_NATIVE_SCENE_WINDOW_WAIT_AND_CAMERA_PASSED");
        yield return CheckFunctionMenu(runtime, ui, originalMask);
        yield return CheckFullMiniMap(runtime, ui);
        yield return CheckSceneUiEnvironment(runtime, ui);
    }
    static IEnumerator CheckFunctionMenu(OfficialMainlineMapRuntime runtime, OfficialWorldUiRenderer ui, int originalCameraMask)
    {
        object hud = Read(runtime, "hud");
        var entry = ui.Find("WorldCanvas", "/WorldCanvas").GetComponentsInChildren<Button>(true)
            .Single(button => button.name == "EntryBtnFolded" && button.GetComponentsInParent<Transform>(true)
                .Any(parent => parent.name == "FunctionEntryFunc"));
        Require(entry.gameObject.activeInHierarchy, "Exercise the actual visible world function menu entry");
        var manager = ui.NativeWindows.Manager;
        var camera = ((OfflineWorldCameraSession)Read(runtime, "nativeWorldCamera")).Rig.Camera;
        GameObject cached = null;
        int requests = 0;
        string requested = null;
        var requestProperty = hud.GetType().GetProperty("FunctionRequested");
        var previous = (Action<string>)requestProperty.GetValue(hud);
        requestProperty.SetValue(hud, (Action<string>)(key => { requests++; requested = key; }));
        try
        {
            // First close by the authored mask; then reopen the original cached
            // popup, close through an entry callback, and finally its close button.
            for (int pass = 0; pass < 3; pass++)
            {
                entry.onClick.Invoke();
                float deadline = Time.realtimeSinceStartup + 10;
                PopupWindow popup;
                while (!(popup = manager.GetWindow("FunctionEntryDialog")) || popup.State != PopupWindow.EState.Show)
                {
                    Require(Time.realtimeSinceStartup < deadline, "Open the menu through the real HUD listener and source queue");
                    yield return null;
                }
                Require(popup.WindowPath == "FunctionEntry/FunctionEntryDialog/FunctionEntryDialog"
                    && popup.MaskType == (WindowMaskType)1 && !popup.FullScreen,
                    "The live menu retains its current source path, normal mask and fullscreen setting");
                Require(camera.cullingMask == originalCameraMask, "The source menu leaves the map camera visible");
                Require(!(bool)Call(runtime, "AreStoryWindowsClosed"), "The live function menu blocks the actual story predicate");
                if (cached == null) cached = popup.gameObject;
                else Require(ReferenceEquals(cached, popup.gameObject), "The original non-duplicate factory reuses its cached menu");
                Require(ReferenceEquals(Read(Read(hud, "worldFunctions"), "<Root>k__BackingField"), popup.gameObject),
                    "Menu component bindings target the actual factory instance");
                yield return new WaitForSeconds(.65f);
                if (pass == 0)
                {
                    yield return new WaitForEndOfFrame();
                    ScreenCapture.CaptureScreenshot(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "map10-native-function-menu.png"));
                    yield return new WaitForEndOfFrame();
                    var container = popup.GetComponentInParent<WindowContainer>();
                    container.ReadOnlyMaskList.Single(mask => (int)mask.MaskType == 1).GetComponent<Button>().onClick.Invoke();
                }
                else if (pass == 1)
                {
                    var button = popup.GetComponentsInChildren<Button>(true).First(value => value.name != "CloseBtn"
                        && value.GetComponentsInParent<Transform>(true).Any(parent => parent.name.StartsWith("FunctionEntry", StringComparison.Ordinal)
                            && parent.name != "FunctionEntryDialog" && parent.name != "FunctionEntryShopItem"));
                    var owner = button.transform;
                    while (!owner.name.StartsWith("FunctionEntry", StringComparison.Ordinal)) owner = owner.parent;
                    string key = owner.name;
                    button.onClick.Invoke();
                    Require(requests == 1 && requested == key, "A reused menu invokes its bound feature once after native closure");
                }
                else popup.GetComponentsInChildren<Button>(true).Single(button => button.name == "CloseBtn").onClick.Invoke();
                deadline = Time.realtimeSinceStartup + 5;
                while (manager.GetWindow("FunctionEntryDialog") || popup.State != PopupWindow.EState.Hide)
                {
                    Require(Time.realtimeSinceStartup < deadline, "The original menu close animation returns the instance to its factory");
                    yield return null;
                }
                Require(Read(hud, "worldFunctions") == null, "Mask, feature and close-button closure clear the view reference");
                Require((bool)Call(runtime, "AreStoryWindowsClosed"), "Menu closure releases the actual story predicate");
            }
        }
        finally { requestProperty.SetValue(hud, previous); }
        Debug.Log("MAP10_NATIVE_FUNCTION_MENU_PASSED");
    }
    static IEnumerator CheckFullMiniMap(OfficialMainlineMapRuntime runtime, OfficialWorldUiRenderer ui)
    {
        object module = Read(runtime, "miniMap");
        var data = (OfficialMap11UiData)Read(module, "miniMapUiData");
        var small = (GameObject)Read(module, "nativeMiniMap");
        string path = data.components.Single(row => row.panel == "MiniMapMaskedUI" && row.type == "MiniMapMaskedUI").fields.MiniMapBtn;
        var entry = small.transform.Find(path.Substring("/MiniMapMaskedUI/".Length)).GetComponent<Button>();
        var manager = ui.NativeWindows.Manager;
        string mark = data.minimapMarks[0].name;
        bool selected = false;
        GameObject previous = null;
        for (int pass = 0; pass < 2; pass++)
        {
            entry.onClick.Invoke();
            float deadline = Time.realtimeSinceStartup + 10;
            PopupWindow popup;
            while (!(popup = manager.GetWindow("MiniMapFullScreenPanel")) || popup.State != PopupWindow.EState.Show)
            {
                Require(Time.realtimeSinceStartup < deadline, "Open the full minimap through its actual small-map button");
                yield return null;
            }
            Require(popup.WindowPath == "Map/MiniMap/MiniMapFullScreenPanel" && !popup.CloseByClickMask,
                "The full minimap uses the original window path and mask close policy");
            Require(ReferenceEquals(Read(module, "fullMiniMapPanel"), popup.gameObject)
                && ui.Find("WorldCanvas", "/WorldCanvas").activeInHierarchy,
                "The native map window retains its live source container and uses the factory instance");
            Require(ui.NativeWindows.SceneUi.MainCanvasGroup.alpha == 0 && !ui.NativeWindows.SceneUi.MainCanvasGroup.interactable,
                "The full map hides its world HUD without disabling the original window container");
            Require(!(bool)Call(runtime, "AreStoryWindowsClosed"), "The real full minimap blocks story window conditions");
            var camera = (Camera)Read(module, "fullMiniMapCamera");
            var controller = Read(module, "fullMiniMapController");
            var slider = popup.GetComponentInChildren<Slider>(true);
            Require(camera && camera.enabled && camera.cullingMask == 1 << 30, "The map popup renders its actual native minimap geometry");
            var minimum = (float)Read(controller, "mySizeMin");
            var maximum = (float)Read(controller, "mySizeMax");
            slider.value = 1;
            Require(Mathf.Approximately(camera.orthographicSize, maximum), "The source slider zooms to the actual map camera maximum");
            slider.value = 0;
            Require(Mathf.Approximately(camera.orthographicSize, minimum), "The source slider zooms to the actual map camera minimum");
            var filters = (System.Collections.Generic.Dictionary<string, bool>)Read(module, "miniMapFilters");
            if (pass == 0)
            {
                selected = !filters[mark];
                var items = (System.Collections.Generic.Dictionary<string, GameObject>)Read(module, "miniMapFilterItems");
                var field = data.components.Single(row => row.panel == "MiniMapFullScreenPanel" && row.type == "MiniMapMarkUIFilter").fields;
                popup.transform.Find(field.mEntryBtn.Substring("/MiniMapFullScreenPanel/".Length)).GetComponent<Button>().onClick.Invoke();
                Require(items[mark].activeInHierarchy, "The actual legend entry opens the authored filter dropdown");
                items[mark].GetComponentsInChildren<Button>(true).Single().onClick.Invoke();
                Require(filters[mark] == selected && manager.GetWindow("MiniMapFullScreenPanel"),
                    "A real filter click updates its saved selection while keeping the full map open");
                yield return new WaitForEndOfFrame();
                ScreenCapture.CaptureScreenshot(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "map10-native-full-minimap.png"));
                yield return new WaitForEndOfFrame();
            }
            else
            {
                Require(filters[mark] == selected && !ReferenceEquals(previous, popup.gameObject),
                    "Reopening creates the original duplicate popup and retains the saved filter selection");
            }
            previous = popup.gameObject;
            if (pass == 0)
                popup.transform.Find("Content/CloseBtn_dark").GetComponent<Button>().onClick.Invoke();
            else ui.NativeWindows.CloseAll();
            deadline = Time.realtimeSinceStartup + 5;
            while (manager.GetWindow("MiniMapFullScreenPanel") || previous)
            {
                Require(Time.realtimeSinceStartup < deadline, "Native close and close-all release the map window and camera");
                yield return null;
            }
            Require(Read(module, "fullMiniMapPanel") == null && Read(module, "fullMiniMapController") == null
                && Read(module, "fullMiniMapCamera") == null && !camera,
                "Every source close path releases the full minimap view and its dedicated camera");
            Require((bool)Call(runtime, "AreStoryWindowsClosed") && small.activeInHierarchy
                && ui.NativeWindows.SceneUi.MainCanvasGroup.alpha == 1 && ui.NativeWindows.SceneUi.MainCanvasGroup.interactable,
                "Closing the full minimap restores the small map and real window predicate");
        }
        Debug.Log("MAP10_NATIVE_FULL_MINIMAP_PASSED");
    }
    static IEnumerator CheckSceneUiEnvironment(OfficialMainlineMapRuntime runtime, OfficialWorldUiRenderer ui)
    {
        var scene = ui.NativeWindows.SceneUi;
        var group = scene.MainCanvasGroup;
        scene.Main.Apply(new StoryPlayMainUIEnvParam { NodeId = 31, IsHide = true });
        scene.Main.Apply(new StoryPlayMainUIEnvParam { NodeId = 32, IsHide = true });
        scene.Main.Apply(new StoryPlayMainUIEnvParam { NodeId = 31 });
        Require(group.alpha == 0 && !group.interactable && !group.blocksRaycasts && group.gameObject.activeInHierarchy,
            "The original main UI environment retains other node references without deactivating the scene");
        var operation = ui.NativeWindows.OpenPrefab("TalkDialog");
        float deadline = Time.realtimeSinceStartup + 10;
        while (!operation.IsDone || operation.PopupWindow.State != PopupWindow.EState.Show)
        { Require(Time.realtimeSinceStartup < deadline, "The hidden scene can still open its actual source talk popup"); yield return null; }
        Require(operation.GameObject.activeInHierarchy && !(bool)Call(runtime, "AreStoryWindowsClosed"),
            "A live native story popup continues to block the actual wait while scene UI is hidden");
        scene.Main.Apply(new StoryPlayMainUIEnvParam { IsForce = true, IsHide = true });
        scene.Main.Apply(new StoryPlayMainUIEnvParam { NodeId = 32 });
        Require(group.alpha == 0, "Force hiding clears node references and retains its independent source lock");
        object external = new object();
        scene.SetActiveUIVisible(external, false);
        scene.Main.Apply(new StoryPlayMainUIEnvParam { IsForce = true });
        Require(group.alpha == 0, "Main UI force-show retains another UI root manager owner");
        scene.SetActiveUIVisible(external, true);
        Require(group.alpha == 1 && group.interactable && group.blocksRaycasts, "The final original visibility owner restores all group input flags");
        ui.NativeWindows.Close("TalkDialog", true);
        scene.Other.Apply(new StoryPlayEnvOtherUIParam { RefSource = "scene-env-validation", IsShow = false });
        var back = ui.Find("WorldCanvas", "/WorldCanvas").transform.Find("Content/Content/WorldPanel/Anim/Left/ReturnBtn/ReturnHomeBtn");
        Require(!back.gameObject.activeSelf && group.alpha == 1, "Other UI hiding is independent of the main group visibility");
        scene.ResetStory();
        Require(back.gameObject.activeSelf && group.alpha == 1, "Original environment reset restores its retained other UI references");
        yield return null;
        Debug.Log("MAP10_NATIVE_SCENE_UI_ENVIRONMENT_PASSED");
    }
    static async UniTask Verify()
    {
        var bindings = new NativeStoryWindowBindings(10);
        using var manager = new WindowManager();
        using var host = new NativeStoryWindowFactoryHost(bindings, manager, "Map10/UI/");
        using var factory = new PopupWindowsFactory(host);
        var state = new NativeStoryWindowState(manager);
        var inactive = new GameObject("Inactive original container binding"); inactive.SetActive(false);
        var world = UnityEngine.Object.Instantiate(Resources.Load<GameObject>("Map10/UI/WorldCanvas"), inactive.transform, false);
        world.name = "WorldCanvas"; world.SetActive(false);
        // This test isolates the original Popup subtree; the complete live world
        // HUD is exercised immediately afterwards by the normal island entry.
        world.transform.Find("Content/Content").gameObject.SetActive(false);
        var blurObject = new GameObject("Original window blur capture");
        var blur = blurObject.AddComponent<MainlineMapTrackingBlurCapture>();
        blur.Initialize(Resources.Load<Material>("World/Mainline/ScreenBlur"));
        var containers = bindings.BindContainers(world, "WorldCanvas", manager, factory, host, blur);
        Require(containers.Length == 1 && containers[0].ReadOnlyMaskList.Count == 3,
            "The actual world prefab restores its original local container and ordered three-mask list");
        world.transform.SetParent(null, false);
        var scaler = world.GetComponent<CanvasScaler>() ?? world.AddComponent<CanvasScaler>();
        scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize; scaler.referenceResolution = new Vector2(1080, 1920);
        world.SetActive(true);
        Require(manager.GetContainer(WindowLifeType.Local) == containers[0], "The actual source container registers itself");
        var source = JObject.Parse(Resources.Load<TextAsset>("Map10/Windows/window-bindings").text);
        int restored = 0;
        foreach (var prefab in source["prefabs"].Where(row => row["bindings"].Any(binding => (string)binding["type"] == "PopupWindow")))
        {
            string asset = ((string)prefab["originalPath"]).Substring("Assets/Prefabs/".Length);
            var lease = host.LoadAssetAsync(asset);
            var window = lease.Result.GetComponent<PopupWindow>();
            var fields = prefab["bindings"].First(row => (string)row["type"] == "PopupWindow")["fields"];
            Require(!window.gameObject.activeInHierarchy && (int)window.WindowType == (int)fields["mWindowType"]
                && (int)window.MaskType == (int)fields["mMaskType"] && window.FullScreen == ((int)fields["mFullScreen"] != 0),
                "Every original native popup restores its actual type/mask/fullscreen metadata: " + asset);
            restored++;
        }
        Require(restored > 20, "Exercise the entire recovered current popup registry");
        Debug.Log("MAP10_NATIVE_WINDOW_ALL_PREFABS_PASSED count=" + restored);
        var talk = new PopupWindowOperation("Story/TalkDialog", null, false, WindowLifeType.Local, null, false, manager.WindowQueuePriorityProvider);
        manager.Popup(null, talk);
        Require(state.IsPopingUp && !StoryWindowWait.IsAllNoTipWinClosed(state), "An actual queued talk operation blocks before opening");
        var openingTask = talk.ToUniTask();
        Require(openingTask.Status == UniTaskStatus.Pending, "The original operation task waits for native completion");
        await openingTask;
        Require(manager.OpeningWindow, "The original task resumes synchronously inside OnAfterDoneComplete before opening=false");
        float deadline = Time.realtimeSinceStartup + 10;
        while (!talk.IsDone || manager.OpeningWindow) { Require(Time.realtimeSinceStartup < deadline, "Open the original TalkDialog"); await UniTask.NextFrame(); }
        Require(talk.PopupWindow.State == PopupWindow.EState.Showing && !StoryWindowWait.IsAllNoTipWinClosed(state),
            "The original operation completes during the actual source animation while its dialog blocks story waits");
        var mask = containers[0].ReadOnlyMaskList.Single(row => row.MaskType == WindowMaskType.InvisibleMask);
        Require(mask.AttachWindow == talk.PopupWindow && mask.gameObject.activeInHierarchy,
            "Original TalkDialog uses the actual invisible mask from WorldCanvas");
        var masks = NativeStoryMaskHost.Create(world.transform);
        masks.BindNativeWindows(state);
        var wait = StoryWindowWait.Wait(() => state, masks.Manager, CancellationToken.None);
        Require(wait.Status == UniTaskStatus.Pending, "The actual original wait remains pending while TalkDialog is in its container");
        manager.Close(talk.GameObject);
        Require(StoryWindowWait.IsAllNoTipWinClosed(state), "Original close removes container membership before hide completion");
        await wait;
        var confirm = new PopupWindowOperation("ConfirmDialog/CostItemConfirmDialog", null, false, WindowLifeType.Local, null, false, manager.WindowQueuePriorityProvider);
        manager.Popup(null, confirm);
        deadline = Time.realtimeSinceStartup + 10;
        while (!confirm.IsDone || manager.OpeningWindow) { Require(Time.realtimeSinceStartup < deadline, "Open the original blur dialog"); await UniTask.NextFrame(); }
        var blurMask = containers[0].ReadOnlyMaskList.OfType<WindowBlurMask>().Single();
        Require(blurMask.AttachWindow == confirm.PopupWindow, "The original blur mask attaches through WindowContainer");
        await UniTask.Delay(TimeSpan.FromSeconds(.65));
        string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        await UniTask.WaitForEndOfFrame();
        ScreenCapture.CaptureScreenshot(Path.Combine(work, "map10-native-window-container.png"));
        blurMask.GetComponent<Button>().onClick.Invoke();
        Require(!manager.Windows.Contains(confirm.PopupWindow), "The actual source mask button closes through the native manager");
        await UniTask.Delay(TimeSpan.FromSeconds(.5));
        Require(StoryWindowWait.IsAllNoTipWinClosed(state), "Original show/mask close releases story waits");
        using (var cancellation = new CancellationTokenSource())
        {
            var pending = new PopupWindowOperation();
            var task = pending.ToUniTask(cancellation.Token);
            cancellation.Cancel();
            bool cancelled = false;
            try { await task; } catch (OperationCanceledException) { cancelled = true; }
            Require(cancelled, "The original pooled task handles token cancellation");
        }
        foreach (var result in new[] { PopupWindowOperationResult.Fail, PopupWindowOperationResult.Cacnel })
        {
            var pending = new PopupWindowOperation(); var task = pending.ToUniTask();
            pending.Done(result);
            Exception failure = null;
            try { await task; } catch (Exception error) { failure = error; }
            Require(result == PopupWindowOperationResult.Fail ? failure is PopupWindowException : failure is PopupWindowCancelException,
                "Original failure/cancel completion keeps its distinct exception and reuses the pooled source safely");
        }
        masks.BindNativeWindows(null);
        UnityEngine.Object.Destroy(world); UnityEngine.Object.Destroy(inactive); UnityEngine.Object.Destroy(blurObject);
        await UniTask.NextFrame();
        Debug.Log("MAP10_NATIVE_WINDOW_BINDINGS_PASSED");
    }
}
