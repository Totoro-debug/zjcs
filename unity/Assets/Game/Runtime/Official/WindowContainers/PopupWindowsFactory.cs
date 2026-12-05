// Migrated selected source; see current-window-container-source-manifest.json.
using Object = UnityEngine.Object;
using Zjcs.Official.World.Map13MiniMapWindows;
using Zjcs.Official.WindowOperations;
using WindowLifeType = Zjcs.Official.World.Map13MiniMapWindows.WindowLifeType;
namespace Zjcs.Official.WindowContainers
{
using Object = UnityEngine.Object;
using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;

public class PopupWindowsFactory : IPopupWindowsFactory, IDisposable
{
    private const int kMaxWindowCachedCount = 6;
    private readonly IWindowFactoryHost mServiceProvider;
    private Dictionary<PopupWindow, CreatePopupWindowHandle> mPopupWindowHandleDict = new Dictionary<PopupWindow, CreatePopupWindowHandle>();
    private Dictionary<string, CachedWindow> mCachedWindows = new Dictionary<string, CachedWindow>();
    private List<CachedWindow> mCacheWindowTemp = new List<CachedWindow>();
    public PopupWindowsFactory(IWindowFactoryHost serviceProvider) { mServiceProvider = serviceProvider; }
    public void Dispose()
    {
        mCachedWindows.Clear();
        foreach (KeyValuePair<PopupWindow, CreatePopupWindowHandle> item in mPopupWindowHandleDict) item.Value.Dispose();
        mPopupWindowHandleDict.Clear();
    }
    public async UniTask<PopupWindow> Get(string windowPath, string windowName, WindowLifeType lifeType, IWindowContainer container, CancellationToken cancellationToken)
    {
        if (mCachedWindows.TryGetValue(windowName, out CachedWindow value))
        { value.UpdateUseTime(Time.frameCount); return value.Window; }
        IWindowAssetOperation handle = await LoadWindowAsset(mServiceProvider, windowPath, cancellationToken);
        GameObject instance = mServiceProvider.InstantiateInactive(handle.Result, container.transform, false);
        instance.name = windowName;
        mServiceProvider.InjectGameObject(instance);
        PopupWindow window = instance.GetComponent<PopupWindow>();
        mPopupWindowHandleDict.Add(window, new CreatePopupWindowHandle(instance, handle, mServiceProvider));
        window.WindowPath = windowPath; window.WindowName = windowName; window.WindowLifeType = lifeType;
        if (!window.IsDuplicate)
        {
            value = new CachedWindow(window, Time.frameCount);
            mCachedWindows.Add(windowName, value);
        }
        return window;
    }
    public void Return(PopupWindow window)
    {
        if (window.IsDuplicate) DisposeWindow(window, false);
    }
    private void DisposeWindow(PopupWindow window, bool tryUnloadAsset)
    {
        if (mPopupWindowHandleDict.Remove(window, out CreatePopupWindowHandle handle))
        { handle.Release(tryUnloadAsset); handle.Dispose(); }
    }
    public void TryDestroyLeastUsedCachedWindow(Func<PopupWindow, bool> excludePredicate)
    {
        if (mCachedWindows.Count <= 6) return;
        mCacheWindowTemp.Clear();
        foreach (CachedWindow value in mCachedWindows.Values)
            if (!excludePredicate(value.Window)) mCacheWindowTemp.Add(value);
        mCacheWindowTemp.Sort(CompareCacheWindow);
        int count = mCachedWindows.Count - 6;
        while (mCacheWindowTemp.Count > 0 && count-- > 0)
        {
            // The source repeatedly selects Last without removing it from this
            // temporary list. Preserve this observable behavior exactly.
            PopupWindow window = mCacheWindowTemp.Last().Window;
            mCachedWindows.Remove(window.WindowName);
            DisposeWindow(window, true);
        }
    }
    private int CompareCacheWindow(CachedWindow x, CachedWindow y) { return y.LastUseTime.CompareTo(x.LastUseTime); }
    private async UniTask<IWindowAssetOperation> LoadWindowAsset(IWindowFactoryHost resourceLoader, string windowName, CancellationToken cancellationToken)
    {
        IWindowAssetOperation handle = resourceLoader.LoadAssetAsync("UI/" + windowName + ".prefab");
        await ((IEnumerator)handle).WithCancellation(cancellationToken);
        GameObject result = handle.Result;
        if (result == null)
        { Debug.LogError("Window Asset not exist:" + windowName); return null; }
        if (!result.TryGetComponent<PopupWindow>(out _))
        { Debug.LogError("Window has not PopupWindow component:" + windowName); return null; }
        return handle;
    }
    public void DestroyWindows(Predicate<PopupWindow> predicate = null)
    {
        mCacheWindowTemp.Clear();
        foreach (CachedWindow value in mCachedWindows.Values)
            if (predicate == null || predicate(value.Window)) mCacheWindowTemp.Add(value);
        if (mCacheWindowTemp.Count <= 0) return;
        foreach (CachedWindow item in mCacheWindowTemp)
        { mCachedWindows.Remove(item.Window.WindowName); DisposeWindow(item.Window, true); }
    }
}

}
