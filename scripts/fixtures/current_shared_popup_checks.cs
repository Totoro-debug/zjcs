using System;
using System.Reflection;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.World.Map13MiniMapWindows;

public static class CurrentSharedPopupChecks
{
    sealed class Host : IMap13PopupWindowHost
    {
        public GAction<GameObject> OnWindowsOpening { get; } = new GAction<GameObject>();
        public GAction<GameObject> OnWindowOpened { get; } = new GAction<GameObject>();
        public GAction<GameObject> OnWindowClosing { get; } = new GAction<GameObject>();
        public GAction<GameObject> OnWindowClosed { get; } = new GAction<GameObject>();
        public GAction<GameObject> OnWindowFullScreenDisplayChanged { get; } = new GAction<GameObject>();
        public void Close(GameObject window, bool instant) => window.GetComponent<PopupWindow>().Hide(instant).Forget();
    }
    static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); }
    static void Set(object owner, string field, object value) => owner.GetType().GetField(field, BindingFlags.Instance | BindingFlags.NonPublic).SetValue(owner, value);
    static PopupWindow Window(string name, Host host, Transform parent = null)
    {
        var root = new GameObject(name, typeof(RectTransform)); root.SetActive(false);
        if (parent) root.transform.SetParent(parent, false);
        var popup = root.AddComponent<PopupWindow>(); popup.WindowManager = host;
        return popup;
    }
    static PopupWindowFullScreenOverride Override(Transform parent, bool fullScreen)
    {
        var root = new GameObject("Original full-screen override"); root.SetActive(false); root.transform.SetParent(parent, false);
        var value = root.AddComponent<PopupWindowFullScreenOverride>(); Set(value, "mFullScreen", fullScreen); return value;
    }

    public static async UniTask Verify(CancellationToken token)
    {
        var host = new Host(); var outer = Window("Shared original outer window", host);
        GameObject last = null; int changed = 0, opening = 0, opened = 0, closing = 0, closed = 0;
        using var displaySubscription = host.OnWindowFullScreenDisplayChanged.Subscribe(window => { last = window; changed++; });
        using var openingSubscription = host.OnWindowsOpening.Subscribe(_ => opening++);
        using var openedSubscription = host.OnWindowOpened.Subscribe(_ => opened++);
        using var closingSubscription = host.OnWindowClosing.Subscribe(_ => closing++);
        using var closedSubscription = host.OnWindowClosed.Subscribe(_ => closed++);
        await outer.Show(true);
        Require(outer.State == PopupWindow.EState.Show && opening == 1 && opened == 1 && !outer.FullScreenDisplay,
            "The shared complete class retains native activation and window notifications");
        var first = Override(outer.transform, true); var second = Override(outer.transform, false);
        first.gameObject.SetActive(true);
        Require(outer.FullScreenDisplay && changed == 1 && last == outer.gameObject, "An enabled full-screen override notifies its original owner");
        second.gameObject.SetActive(true);
        Require(!outer.FullScreenDisplay && changed == 2, "The most recently enabled override can suppress the base full-screen state");
        first.gameObject.SetActive(false);
        Require(!outer.FullScreenDisplay && changed == 2, "Removing an older override does not send an unchanged notification");
        first.gameObject.SetActive(true);
        Require(outer.FullScreenDisplay && changed == 3, "Re-enabled overrides return to the end of the original stack");
        first.gameObject.SetActive(false);
        Require(!outer.FullScreenDisplay && changed == 4, "Removing the latest override restores its predecessor");
        second.gameObject.SetActive(false);
        Require(!outer.FullScreenDisplay && changed == 4, "Removing an equivalent override restores the base without a notification");
        Set(outer, "mMaskType", WindowMaskType.BlurMask);
        Require(outer.FullScreenDisplay, "The original blur-mask base is full-screen");
        second.gameObject.SetActive(true);
        Require(!outer.FullScreenDisplay && changed == 5, "An explicit false override takes precedence over a blur mask");
        second.gameObject.SetActive(false);
        Require(outer.FullScreenDisplay && changed == 6, "Disabling the override restores the blur-mask base");
        Set(outer, "mMaskType", WindowMaskType.None);
        var inner = Window("Shared original inner window", host, outer.transform);
        await inner.Show(true);
        var nested = Override(inner.transform, true); nested.gameObject.SetActive(true);
        Require(outer.FullScreenDisplay && !inner.FullScreenDisplay && last == outer.gameObject,
            "Nested overrides select the outermost parent window, including the original search order");
        nested.gameObject.SetActive(false);
        var other = Window("Shared original other window", host); await other.Show(true);
        nested.transform.SetParent(other.transform, false); nested.gameObject.SetActive(true);
        Require(outer.FullScreenDisplay && !other.FullScreenDisplay && last == outer.gameObject,
            "A live cached owner is retained when the pooled hierarchy is reparented");
        nested.gameObject.SetActive(false);
        UnityEngine.Object.DestroyImmediate(outer.gameObject);
        nested.gameObject.SetActive(true);
        Require(other.FullScreenDisplay && last == other.gameObject,
            "A destroyed cached Unity owner is resolved again from the current hierarchy");
        nested.gameObject.SetActive(false);
        await other.Hide(true);
        Require(other.State == PopupWindow.EState.Hide && !other.IsVisible && closing == 1 && closed == 1,
            "Shared close notifications and native hide state remain intact");
        UnityEngine.Object.Destroy(other.gameObject);
        await UniTask.NextFrame(token);
        Debug.Log("CURRENT_SHARED_POPUP_OVERRIDE_PASSED");
    }
}
