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
using Zjcs.Official.WindowContainers;
using Zjcs.Official.WindowOperations;
using Zjcs.Official.World.Map13MiniMapWindows;
using Zjcs.Presentation.World;
using WindowLifeType = Zjcs.Official.WindowOperations.WindowLifeType;

public static class Map10NativeWindowsValidation
{
    static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); }
    public static IEnumerator Check() => Verify().ToCoroutine();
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
        masks.BindNativeWindows(null);
        UnityEngine.Object.Destroy(world); UnityEngine.Object.Destroy(inactive); UnityEngine.Object.Destroy(blurObject);
        await UniTask.NextFrame();
        Debug.Log("MAP10_NATIVE_WINDOW_BINDINGS_PASSED");
    }
}
