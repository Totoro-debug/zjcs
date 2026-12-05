using System;
using System.Collections;
using System.Collections.Generic;
using System.Reflection;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.WindowContainers;
using Zjcs.Official.World.Map13MiniMapWindows;

public static class CurrentWindowFactoryChecks
{
    sealed class Owner : IWindowContainer
    {
        public Transform transform { get; }
        public Owner(string name) { transform = new GameObject(name, typeof(RectTransform)).transform; }
    }
    sealed class Lease : IWindowAssetOperation
    {
        public GameObject Result { get; set; }
        public bool Blocked;
        public int Releases;
        public bool Unload;
        public object Current => null;
        public bool MoveNext() => Blocked;
        public void Reset() { }
        public void Release(bool unload) { Releases++; Unload = unload; }
    }
    sealed class Host : IWindowFactoryHost, IMap13PopupWindowHost
    {
        public GameObject Prefab;
        public readonly List<string> Loads = new List<string>();
        public readonly List<Lease> Leases = new List<Lease>();
        public int Injected;
        public bool Block;
        public GAction<GameObject> OnWindowsOpening { get; } = new GAction<GameObject>();
        public GAction<GameObject> OnWindowOpened { get; } = new GAction<GameObject>();
        public GAction<GameObject> OnWindowClosing { get; } = new GAction<GameObject>();
        public GAction<GameObject> OnWindowClosed { get; } = new GAction<GameObject>();
        public GAction<GameObject> OnWindowFullScreenDisplayChanged { get; } = new GAction<GameObject>();
        public void Close(GameObject value, bool instant) => throw new InvalidOperationException("Unexpected mask close");
        public IWindowAssetOperation LoadAssetAsync(string path)
        {
            Loads.Add(path); var lease = new Lease { Result = Prefab, Blocked = Block }; Leases.Add(lease); return lease;
        }
        public GameObject InstantiateInactive(GameObject prefab, Transform parent, bool worldPositionStays)
        {
            Require(!worldPositionStays, "Original factory preserves local coordinates");
            var instance = UnityEngine.Object.Instantiate(prefab, parent, worldPositionStays);
            Require(!instance.activeSelf, "Original factory creates inactive instances before injection"); return instance;
        }
        public void InjectGameObject(GameObject instance)
        {
            Require(!instance.activeInHierarchy, "Original injection precedes activation");
            instance.GetComponent<PopupWindow>().WindowManager = this; Injected++;
        }
    }
    static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); }
    static void Set(object owner, string name, object value) => owner.GetType().GetField(name, BindingFlags.NonPublic | BindingFlags.Instance).SetValue(owner, value);
    static int Cached(PopupWindowsFactory factory) => ((IDictionary)typeof(PopupWindowsFactory)
        .GetField("mCachedWindows", BindingFlags.NonPublic | BindingFlags.Instance).GetValue(factory)).Count;
    public static async UniTask Verify(CancellationToken token)
    {
        var owner = new Owner("Native factory owner"); var other = new Owner("Another native factory owner");
        var prefab = new GameObject("Original popup prefab", typeof(RectTransform)); prefab.SetActive(false);
        var popup = prefab.AddComponent<PopupWindow>(); Set(popup, "mWindowType", WindowType.Panel);
        var host = new Host { Prefab = prefab };
        using (var factory = new PopupWindowsFactory(host))
        {
            var panel = await factory.Get("Original/Panel", "Panel", WindowLifeType.Local, owner, token);
            Require(host.Loads[0] == "UI/Original/Panel.prefab" && panel.WindowPath == "Original/Panel"
                && panel.WindowName == "Panel" && host.Injected == 1 && Cached(factory) == 1,
                "Original resource path, metadata and injection are retained");
            factory.Return(panel); Require(host.Leases[0].Releases == 0, "Returning a nonduplicate retains its owned asset");
            var cached = await factory.Get("Other/Panel", "Panel", WindowLifeType.Global, other, token);
            Require(cached == panel && cached.transform.parent == owner.transform && cached.WindowLifeType == WindowLifeType.Local
                && cached.WindowPath == "Original/Panel" && host.Loads.Count == 1,
                "The original name-only cache preserves its existing parent, path and lifetime");
            Set(popup, "mWindowType", WindowType.Dialog);
            var first = await factory.Get("Original/Dialog", "Dialog", WindowLifeType.Global, owner, token);
            var second = await factory.Get("Original/Dialog", "Dialog", WindowLifeType.Global, owner, token);
            Require(first != second && Cached(factory) == 1, "Duplicate dialogs create separate owned instances");
            factory.Return(first); factory.Return(first);
            Require(host.Leases[1].Releases == 1 && !host.Leases[1].Unload,
                "Duplicate returns release their asset once without unloading");
            factory.DestroyWindows(window => window == panel);
            Require(Cached(factory) == 0 && host.Leases[0].Releases == 1 && host.Leases[0].Unload,
                "Conditional cache destruction releases only matching cached assets");
        }
        Require(host.Leases[2].Releases == 1 && !host.Leases[2].Unload, "Factory disposal releases remaining duplicate handles once");
        Set(popup, "mWindowType", WindowType.Panel);
        var eviction = new Host { Prefab = prefab };
        using (var factory = new PopupWindowsFactory(eviction))
        {
            for (int index = 0; index < 8; index++)
            {
                await factory.Get("Original/Panel" + index, "Panel" + index, WindowLifeType.Local, owner, token);
                await UniTask.NextFrame(token);
            }
            factory.TryDestroyLeastUsedCachedWindow(window => window.WindowName == "Panel0");
            Require(Cached(factory) == 7 && eviction.Leases[1].Releases == 1 && eviction.Leases[1].Unload
                && eviction.Leases[0].Releases == 0 && eviction.Leases[2].Releases == 0,
                "The native six-entry threshold preserves source repeated-Last eviction and excludes live windows");
            factory.DestroyWindows(); Require(Cached(factory) == 0, "Original destroy-all removes every remaining cached window");
        }
        foreach (var lease in eviction.Leases) Require(lease.Releases == 1 && lease.Unload, "Cache assets release exactly once");
        var blocked = new Host { Prefab = prefab, Block = true };
        using (var factory = new PopupWindowsFactory(blocked))
        using (var cancellation = CancellationTokenSource.CreateLinkedTokenSource(token))
        {
            var pending = factory.Get("Original/Pending", "Pending", WindowLifeType.Local, owner, cancellation.Token);
            cancellation.Cancel(); bool canceled = false;
            try { await pending; } catch (OperationCanceledException) { canceled = true; }
            Require(canceled && blocked.Injected == 0 && Cached(factory) == 0 && blocked.Leases[0].Releases == 0,
                "Original asset-load cancellation never creates or caches a popup and leaves handle cleanup to the resource owner");
        }
        UnityEngine.Object.Destroy(owner.transform.gameObject); UnityEngine.Object.Destroy(other.transform.gameObject);
        UnityEngine.Object.Destroy(prefab); await UniTask.NextFrame(token);
        Debug.Log("CURRENT_WINDOW_FACTORY_NATIVE_PASSED");
    }
}
