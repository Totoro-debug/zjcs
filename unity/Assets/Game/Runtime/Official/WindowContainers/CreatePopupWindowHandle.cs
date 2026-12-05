// Migrated selected source; see current-window-container-source-manifest.json.
using Object = UnityEngine.Object;
using Zjcs.Official.World.Map13MiniMapWindows;
using Zjcs.Official.WindowOperations;
using WindowLifeType = Zjcs.Official.World.Map13MiniMapWindows.WindowLifeType;
namespace Zjcs.Official.WindowContainers
{
using Object = UnityEngine.Object;
using System;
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

}
