// Migrated selected source; see current-window-container-source-manifest.json.
using Object = UnityEngine.Object;
using Zjcs.Official.World.Map13MiniMapWindows;
using Zjcs.Official.WindowOperations;
using WindowLifeType = Zjcs.Official.World.Map13MiniMapWindows.WindowLifeType;
namespace Zjcs.Official.WindowContainers
{
using Object = UnityEngine.Object;
using System.Collections;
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

}
