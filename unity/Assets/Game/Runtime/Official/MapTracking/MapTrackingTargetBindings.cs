using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeTerrain.Common;
using Zjcs.Official.StoryPlayables;

namespace Zjcs.Official.MapTracking
{
    public interface ITrackingEntity
    {
        int PlacementId { get; }
        EcEntityIdentifier Id { get; }
    }
    public interface ITrackingTask
    {
        long TaskId { get; }
        (long current, long target) GetProgress();
    }
    public sealed class TrackingItemInfo
    {
        public int ClassId, AgioItemId, ItemType, Quality;
        public string Icon;
    }
    public interface ITrackingFacts
    {
        TrackingItemInfo Item(int id);
        string MonsterIcon(int id);
        string EntityIcon(int mapClassId, int placementId);
        string EntityHeadPath(int mapClassId, int placementId);
        string DefaultHeadPath { get; }
        List<Pos2d> EntityBody(int mapClassId, int placementId);
    }
    public interface ITrackingItemIcons
    {
        ItemIcon GetIcon(int itemId, Transform slot);
        void RecycleIcon(ItemIcon icon);
    }
    internal static class TrackingResources
    {
        public static IProfessionAssetOperation<Sprite> AddSprite(ITrackingResources loader, string address, ref TrackingDisposableBag bag)
            => bag.Add(loader.LoadSprite(address));
        public static IProfessionAssetOperation<GameObject> AddPrefab(ITrackingResources loader, string address, ref TrackingDisposableBag bag)
            => bag.Add(loader.LoadPrefab(address));
    }
    public struct TrackingDisposableBag : IDisposable
    {
        private ProfessionResourceOperationBag bag;
        public T Add<T>(T value) where T : IDisposable
        {
            if (bag == null) bag = new ProfessionResourceOperationBag();
            return bag.Add(value);
        }
        public void Dispose() => bag?.Dispose();
    }
    [Serializable]
    public sealed class TrackingHeadSlot
    {
        [SerializeField] private Transform mPreviewSlot;
        public Transform PreviewSlot => mPreviewSlot;
        public Func<GameObject, Transform, GameObject> Instantiate { get; set; }
        public GameObject CreateMapEntityIcon(GameObject prefab)
        {
            if (Instantiate == null) throw new InvalidOperationException("Bind the owning tracking UI factory before creating a native head.");
            GameObject result = Instantiate(prefab, mPreviewSlot);
            result.GetComponent<RectTransform>().anchoredPosition = Vector2.zero;
            return result;
        }
    }
    internal static class TrackingHead
    {
        public static void DestroyActiveChildren(Transform parent)
        {
            foreach (Transform child in parent) if (child.gameObject.activeSelf) UnityEngine.Object.Destroy(child.gameObject);
        }
        public static void DestroyChildren(Transform parent)
        {
            foreach (Transform child in parent) UnityEngine.Object.Destroy(child.gameObject);
        }
        public static GameObject Create(ITrackingResources resources, string path, TrackingHeadSlot slot, ref TrackingDisposableBag bag)
        {
            if (string.IsNullOrEmpty(path)) return null;
            GameObject prefab = bag.Add(resources.LoadPrefab(path)).Result;
            return prefab == null ? null : slot.CreateMapEntityIcon(prefab);
        }
    }
}
