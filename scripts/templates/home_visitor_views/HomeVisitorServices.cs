using System;
using System.Collections.Generic;
using UnityEngine;

namespace Zjcs.Official.HomeVisitorViews
{
    // Configuration projections retain the original enum ordinals and model path.
    public sealed class HomeVisitorItemInfo { public int Quality; }
    public sealed class HomeVisitorNpcInfo { public int BodyType; public string HomeFigureModel; }

    public interface IHomeVisitorAsset<T> where T : UnityEngine.Object
    {
        T Result { get; }
        void Release(bool tryUnloadAsset);
    }

    public interface IHomeVisitorViewServices
    {
        bool InMyHome { get; }
        HomeVisitConfig Config { get; }
        IDisposable SubscribeGameObjectClick(Action<GameObject> callback);
        void PopupReceiveBlessingCard(int index);
        HomeVisitorItemInfo GetItemInfo(int itemId);
        HomeVisitorNpcInfo GetNpcInfo(int npcId);
        IHomeVisitorAsset<T> LoadAssetByGuid<T>(string guid) where T : UnityEngine.Object;
        IHomeVisitorAsset<GameObject> LoadPrefab(string path);
        GameObject Instantiate(GameObject prefab, Transform parent, bool worldPositionStays);
        void Play(GameObject prefab, GameObject source, GameObject target);
        void InitPlayerAppearance(Component appearance, long playerId, bool forceUpdateInfo, Action completed);
    }
}
