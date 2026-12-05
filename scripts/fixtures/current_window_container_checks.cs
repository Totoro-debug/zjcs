using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.WindowContainers;
using Zjcs.Official.WindowOperations;
using Zjcs.Official.World.Map13MiniMapWindows;
using WindowLifeType = Zjcs.Official.World.Map13MiniMapWindows.WindowLifeType;

public static class CurrentWindowContainerChecks
{
    public sealed class PreparingMask : WindowMaskBase
    {
        public UniTaskCompletionSource Ready;
        public bool Reopen;
        public override UniTask Prepare(PopupWindow window, bool reopenWindowInTop, CancellationToken token)
        { Reopen = reopenWindowInTop; return Ready == null ? UniTask.CompletedTask : Ready.Task; }
        protected override void OnAttachToWindow(PopupWindow target) { }
        protected override void OnUnattachToWindow(PopupWindow target) { }
    }
    sealed class Host : IWindowContainerManager, IMap13PopupWindowHost, IWindowContainerApplication
    {
        public readonly List<PopupWindow> Windows = new List<PopupWindow>();
        public int Registrations;
        public WindowContainer Container;
        public GAction OnLowMemory { get; } = new GAction();
        public GAction<GameObject> OnWindowsOpening { get; } = new GAction<GameObject>();
        public GAction<GameObject> OnWindowOpened { get; } = new GAction<GameObject>();
        public GAction<GameObject> OnWindowClosing { get; } = new GAction<GameObject>();
        public GAction<GameObject> OnWindowClosed { get; } = new GAction<GameObject>();
        public GAction<GameObject> OnWindowFullScreenDisplayChanged { get; } = new GAction<GameObject>();
        public void AddContainer(WindowContainer value) { Registrations++; }
        public void RemoveContainer(WindowContainer value) { Registrations--; }
        public void AddWindow(PopupWindow value, string node) { value.WindowNode = node; Windows.Add(value); }
        public void RemoveWindow(PopupWindow value) { Windows.Remove(value); }
        public void Close(GameObject value, bool instant) => Container.Close(value, instant);
    }
    sealed class Factory : IPopupWindowsFactory
    {
        public readonly Dictionary<string, PopupWindow> Assets = new Dictionary<string, PopupWindow>();
        public readonly List<PopupWindow> Returned = new List<PopupWindow>();
        public int Prunes, Destroys;
        public UniTask<PopupWindow> Get(string path, string name, WindowLifeType life, IWindowContainer owner, CancellationToken token)
        {
            var value = Assets[name]; value.transform.SetParent(owner.transform, false);
            value.WindowName = name; value.WindowLifeType = life;
            return UniTask.FromResult(value);
        }
        public void Return(PopupWindow value) => Returned.Add(value);
        public void TryDestroyLeastUsedCachedWindow(Func<PopupWindow, bool> exclude) { Prunes++; }
        public void DestroyWindows(Predicate<PopupWindow> predicate = null) { Destroys++; }
    }
    sealed class Asset : IWindowAssetOperation
    {
        public GameObject Result { get; set; }
        public object Current => null;
        public bool MoveNext() => false;
        public void Reset() { }
        public void Release(bool unload) { }
    }
    sealed class Resources : IWindowFactoryHost
    {
        public GameObject Prefab;
        public Host Host;
        public IWindowAssetOperation LoadAssetAsync(string path) => new Asset { Result = Prefab };
        public GameObject InstantiateInactive(GameObject prefab, Transform parent, bool worldPositionStays) =>
            UnityEngine.Object.Instantiate(prefab, parent, worldPositionStays);
        public void InjectGameObject(GameObject instance) => instance.GetComponent<PopupWindow>().WindowManager = Host;
    }
    static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); }
    static void Set(object owner, string name, object value) => owner.GetType().GetField(name, BindingFlags.NonPublic | BindingFlags.Instance).SetValue(owner, value);
    static PopupWindow Window(string name, WindowType type, Host host)
    {
        var root = new GameObject(name, typeof(RectTransform)); root.SetActive(false);
        var popup = root.AddComponent<PopupWindow>(); popup.WindowManager = host;
        Set(popup, "mWindowType", type); return popup;
    }
    static PopupWindowOperation Op(string name, Action<GameObject> initialize = null) => new PopupWindowOperation(
        "Original/" + name, initialize, false, Zjcs.Official.WindowOperations.WindowLifeType.Local, "NativeStory", false, null);

    public static async UniTask Verify(CancellationToken token)
    {
        var host = new Host(); var factory = new Factory();
        var root = new GameObject("Original native window container", typeof(RectTransform), typeof(Canvas));
        root.SetActive(false); root.GetComponent<Canvas>().sortingOrder = 100;
        var container = root.AddComponent<WindowContainer>(); host.Container = container;
        container.WindowManager = host; container.ApplicationService = host; container.PopupWindowsFactory = factory;
        Set(container, "MaskList", new List<WindowMaskBase>());
        root.SetActive(true);
        Require(host.Registrations == 1 && !container.HasWindowPopup(), "Native enable registers its actual container");
        var show = new AnimationClip(); show.SetCurve("", typeof(Transform), "m_LocalPosition.x", AnimationCurve.Linear(0, 0, .3f, 0));
        var hide = new AnimationClip(); hide.SetCurve("", typeof(Transform), "m_LocalPosition.x", AnimationCurve.Linear(0, 0, .3f, 0));
        var panel = Window("Panel", WindowType.Panel, host); Set(panel, "mShowClip", show); panel.SetHideAnimClip(hide);
        factory.Assets.Add("Panel", panel);
        bool initializedBeforeRegister = false;
        var operation = Op("Panel", _ => initializedBeforeRegister = !host.Windows.Contains(panel));
        await container.OpenWindow(operation, token);
        Require(initializedBeforeRegister && operation.GameObject == panel.gameObject && container.HasWindowType(WindowType.Panel)
            && panel.State == PopupWindow.EState.Showing && panel.Canvas.sortingOrder == 110,
            "Native open registers and sorts the window but completes before its show animation");
        await UniTask.WaitUntil(() => panel.State == PopupWindow.EState.Show, cancellationToken: token);
        var dialog = Window("Dialog", WindowType.Dialog, host); factory.Assets.Add("Dialog", dialog);
        await container.OpenWindow(Op("Dialog"), token);
        Require(dialog.WindowDependence.Parent == panel && panel.WindowDependence.Children.Contains(dialog)
            && dialog.Canvas.sortingOrder == 120 && container.GetTopWindow() == dialog,
            "The original dialog strategy attaches to the most recent panel");
        bool removedAtClosing = false, notReturnedAtClosed = false;
        using var closing = host.OnWindowClosing.Subscribe(go => {
            if (go == panel.gameObject) removedAtClosing = !container.HasWindowType(WindowType.Panel) && !host.Windows.Contains(panel);
        });
        using var closed = host.OnWindowClosed.Subscribe(go => {
            if (go == panel.gameObject) notReturnedAtClosed = !factory.Returned.Contains(panel);
        });
        container.Close(panel.gameObject);
        Require(removedAtClosing && panel.State == PopupWindow.EState.Hiding && panel.IsVisible
            && !container.HasWindowPopup() && dialog.WindowDependence.Parent == null && factory.Returned.Contains(dialog),
            "Native close removes first and starts dependent closes before waiting for the parent animation");
        await UniTask.WaitUntil(() => factory.Returned.Contains(panel), cancellationToken: token);
        Require(notReturnedAtClosed && panel.State == PopupWindow.EState.Hide && !panel.IsVisible && factory.Prunes == 1,
            "Closed is notified before returning the hidden window to the native factory");
        await container.OpenWindow(Op("Panel"), token);
        await UniTask.WaitUntil(() => panel.State == PopupWindow.EState.Show, cancellationToken: token);
        root.SetActive(false);
        Require(host.Registrations == 0 && container.HasWindowPopup() && host.Windows.Count == 0,
            "Disabling unregisters a retained window without clearing the container list");
        root.SetActive(true);
        Require(host.Registrations == 1 && host.Windows.Contains(panel), "Re-enable restores the same original window registration");
        host.OnLowMemory.Invoke(); Require(factory.Destroys == 1, "Native low-memory notification reaches the factory");
        container.CloseAll(true);
        Require(!container.HasWindowPopup() && !container.TryCloseLast(), "Native close-all empties the actual list");
        var source = Window("Native source prefab", WindowType.Panel, host);
        var maskRoot = new GameObject("Native mask preparation", typeof(RectTransform), typeof(Image), typeof(Button));
        maskRoot.SetActive(false); maskRoot.transform.SetParent(root.transform, false);
        var mask = maskRoot.AddComponent<PreparingMask>();
        typeof(WindowMaskBase).GetField("mBtn", BindingFlags.NonPublic | BindingFlags.Instance).SetValue(mask, maskRoot.GetComponent<Button>());
        typeof(WindowMaskBase).GetField("mMaskImg", BindingFlags.NonPublic | BindingFlags.Instance).SetValue(mask, maskRoot.GetComponent<Image>());
        ((List<WindowMaskBase>)container.ReadOnlyMaskList).Add(mask);
        var resources = new Resources { Prefab = source.gameObject, Host = host };
        using (var nativeFactory = new PopupWindowsFactory(resources))
        {
            container.PopupWindowsFactory = nativeFactory;
            mask.Ready = new UniTaskCompletionSource();
            var firstOpen = Op("NativePanel"); var opening = container.OpenWindow(firstOpen, token);
            Require(!opening.Status.IsCompleted() && !container.HasWindowPopup() && host.Windows.Count == 0,
                "Original mask preparation delays registration and activation of the incoming window");
            mask.Ready.TrySetResult(); await opening; mask.Ready = null;
            var actualPanel = firstOpen.GameObject.GetComponent<PopupWindow>();
            Require(mask.AttachWindow == actualPanel && mask.Canvas.sortingOrder == actualPanel.Canvas.sortingOrder - 1,
                "The actual native mask attaches one sorting layer below its window");
            mask.Ready = new UniTaskCompletionSource();
            var reopen = Op("NativePanel"); var reopening = container.OpenWindow(reopen, token);
            Require(mask.Reopen && !reopening.Status.IsCompleted() && container.GetTopWindow() == actualPanel
                && actualPanel.State == PopupWindow.EState.Show, "Top-window duplicate remains displayed until mask preparation finishes");
            mask.Ready.TrySetResult(); await reopening; mask.Ready = null;
            Require(reopen.GameObject == firstOpen.GameObject && actualPanel.State == PopupWindow.EState.Show
                && host.Windows.Count == 1 && container.GetTopWindow() == actualPanel,
                "The original factory and container close and reopen their same cached top panel together");
            Set(source, "mWindowType", WindowType.Dialog);
            var firstDialog = Op("NativeDialog"); await container.OpenWindow(firstDialog, token);
            var replacement = Op("NativeDialog"); await container.OpenWindow(replacement, token);
            var actualDialog = replacement.GameObject.GetComponent<PopupWindow>();
            Require(replacement.GameObject != firstDialog.GameObject && host.Windows.Count == 2
                && actualDialog.WindowDependence.Parent == actualPanel && actualPanel.WindowDependence.Children.Count == 1,
                "The actual native factory replacement closes the previous duplicate and repairs the original parent dependency");
            container.CloseAll(true);
            Require(!container.HasWindowPopup() && host.Windows.Count == 0 && !mask.AttachWindow && !mask.gameObject.activeSelf,
                "The complete native chain closes both actual windows and detaches its mask");
        }
        UnityEngine.Object.Destroy(source.gameObject);
        UnityEngine.Object.Destroy(root); UnityEngine.Object.Destroy(show); UnityEngine.Object.Destroy(hide);
        await UniTask.NextFrame(token);
        host.OnLowMemory.Invoke(); Require(factory.Destroys == 1, "Destroyed containers release their application subscription");
        Debug.Log("CURRENT_WINDOW_CONTAINER_NATIVE_PASSED");
    }
}
