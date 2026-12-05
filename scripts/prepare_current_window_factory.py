"""Migrate the complete selected popup factory with local resource/DI boundary ports."""
import argparse
import hashlib
import json
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_window_container import DEST, wrap

SERVICES = '''using System.Collections;
using UnityEngine;

public interface IWindowAssetOperation : IEnumerator
{
    GameObject Result { get; }
    void Release(bool tryUnloadAsset);
}
public interface IWindowFactoryHost
{
    IWindowAssetOperation LoadAssetAsync(string originalPath);
    GameObject InstantiateInactive(GameObject prefab, Transform parent, bool worldPositionStays);
    void InjectGameObject(GameObject instance);
}
'''

HANDLE = '''using System;
using UnityEngine;

public class CreatePopupWindowHandle : IDisposable
{
    public GameObject GameObject;
    public IWindowAssetOperation AssetOperationHandle;
    public IWindowFactoryHost ServiceProvider;
    private bool mDisposed;
    public CreatePopupWindowHandle(GameObject gameObject, IWindowAssetOperation assetOperationHandle, IWindowFactoryHost serviceProvider)
    { GameObject = gameObject; AssetOperationHandle = assetOperationHandle; ServiceProvider = serviceProvider; }
    public void Release(bool tryUnloadAsset = false) { ReleaseInternal(tryUnloadAsset); }
    public void Dispose() { ReleaseInternal(false); }
    private void ReleaseInternal(bool tryUnloadAsset)
    {
        if (!mDisposed)
        {
            mDisposed = true;
            Object.Destroy(GameObject);
            AssetOperationHandle.Release(tryUnloadAsset);
        }
    }
}
'''

FACTORY = '''using System;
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
'''


def build(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    source = OfficialSource()
    raw = source.prepared_path / 'official-code/framework-firstpass-source/Framework.UI'
    inputs = [raw / name for name in ('PopupWindowsFactory.cs', 'CachedWindow.cs', 'CreatePopupWindowHandle.cs')]
    verified = source.verify_code_files(inputs)
    outputs = {'WindowFactoryServices.cs': SERVICES, 'CreatePopupWindowHandle.cs': HANDLE,
               'PopupWindowsFactory.cs': FACTORY, 'CachedWindow.cs': inputs[1].read_text('utf8')}
    paths = []
    for name, text in outputs.items():
        path = DEST / name
        path.write_bytes(wrap(text))
        meta = Path(str(path) + '.meta')
        if not meta.exists():
            meta.write_bytes(('fileFormatVersion: 2\nguid: ' + hashlib.md5(
                ('zjcs/current-window-containers/' + name).encode()).hexdigest() + '\n').encode())
        paths.extend((path, meta))
    def record(path):
        return dict(path=path.relative_to(ROOT).as_posix(), sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    receipt = ROOT / 'assets/reference/official-map/current-window-factory-source-manifest.json'
    receipt.write_bytes((json.dumps(dict(manifest=source.version, verified_code_inputs=verified,
        inputs=[record(path) for path in inputs],
        tools=[record(Path(__file__).resolve()), record(ROOT / 'scripts/prepare_current_window_container.py')],
        outputs=[record(path) for path in paths],
        operation='Complete current factory, cache records and owned creation handles. Translate both async state machines; replace only resource handle, inactive instantiation, DI and diagnostic formatting with explicit ports. Preserve original name-only cache identity, cached owner/lifetime, duplicate return, six-entry threshold, repeated Last eviction quirk, conditional destruction and idempotent handle release. Actual local asset resolution and island host binding remain separate.'), ensure_ascii=False, indent=2) + '\n').encode())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    build(parser.parse_args().workspace)
