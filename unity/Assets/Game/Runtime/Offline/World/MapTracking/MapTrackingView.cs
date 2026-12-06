using System;
using System.Collections.Generic;
using System.Reflection;
using UnityEngine;
using Zjcs.Official.MapTracking;

namespace Zjcs.Offline.World.MapTracking
{
    // A map owns these original HUD subtrees and services for its entire life.
    // Parent paths are recovered from WorldCanvas, including the safe-area chain.
    public sealed class MapTrackingView : IDisposable
    {
        readonly List<GameObject> roots = new List<GameObject>();
        readonly GameObject inactive;
        readonly DirectionGuiderDataHandler handler;
        readonly PlayerDirectionGuiderItemProvider player;
        readonly Action<GameObject> bindTree;
        readonly ITrackingResources resources;
        readonly ITrackingMapWorld world;
        readonly ITrackingCamera camera;
        readonly ITrackingItemIcons icons;
        readonly ShowMapRequire panels;
        readonly bool ownsData;
        public DirectionGuiderDisplayManager Display { get; }
        public DirectionGuiderDataManager Data { get; }
        bool disposed;

        public MapTrackingView(MapTrackingNativeAssets assets, int mapClassId, GameObject mapRoot,
            Func<string, Transform> find, ITrackingMapWorld world, ITrackingPanelServices services,
            ITrackingCamera camera, ITrackingResources resources, ITrackingItemIcons icons,
            Action<GameObject> bindTree, Camera worldCamera, DirectionGuiderDataManager retainedData = null)
        {
            if (!assets || !mapRoot) throw new ArgumentNullException("Original tracking assets and owning map are required.");
            this.world = world ?? throw new ArgumentNullException(nameof(world));
            this.camera = camera ?? throw new ArgumentNullException(nameof(camera));
            this.resources = resources ?? throw new ArgumentNullException(nameof(resources));
            this.icons = icons ?? throw new ArgumentNullException(nameof(icons));
            this.bindTree = bindTree ?? throw new ArgumentNullException(nameof(bindTree));
            inactive = new GameObject("Inactive original tracking bindings", typeof(RectTransform));
            inactive.SetActive(false);
            inactive.transform.SetParent(mapRoot.transform, false);
            ownsData = retainedData == null;
            Data = retainedData ?? new DirectionGuiderDataManager();
            Display = new DirectionGuiderDisplayManager { MapRoot = mapRoot, Config = assets.DisplayConfig,
                mCameraControlManager = camera, BindItem = BindItem, PoolRootCreated = bindTree };
            if (ownsData) Data.Start(); Display.Start();
            try
            {
                // Exported asset filenames differ from these WorldCanvas node
                // names. Keep the original names when replacing its subtrees.
                var itemRoot = Mount(assets.ItemPanel, assets.ItemParent, "ItemTrackGo");
                var taskRoot = Mount(assets.TaskPanel, assets.TaskParent, "TaskTrackGo ");
                var item = itemRoot.GetComponent<ShowMapRequireItemCount>();
                var task = taskRoot.GetComponent<ShowMapRequireTaskProcess>();
                item.Services = task.Services = services;
                item.DirectionGuiderDataManager = task.DirectionGuiderDataManager = Data;
                item.ResourceLoader = task.ResourceLoader = resources;
                item.Content.SetActive(false); task.Content.SetActive(false);
                // These paths are the exact original common TrackGos parent.
                var parent = find(assets.ItemParent);
                // Original ShowMapRequire.HideAll also visits the other native
                // tracking rows. Initialize the inherited group before mounting
                // the supported providers so serialized placeholder rows stay hidden.
                foreach (Transform previous in parent) previous.gameObject.SetActive(false);
                panels = parent.gameObject.AddComponent<ShowMapRequire>();
                panels.Services = services;
                panels.BindPanels(parent.gameObject, itemRoot, taskRoot);
                Activate(itemRoot, assets.ItemParent, false); Activate(taskRoot, assets.TaskParent, false);
                var wayRoot = Mount(assets.WorldWay, assets.WayParent, "WorldWay");
                var way = wayRoot.GetComponent<DirectionGuiderWorldWayProvider>();
                way.DirectionGuiderDisplayManager = Display;
                var safeRoot = find(assets.SafeAreaPath);
                if (!safeRoot) throw new InvalidOperationException("Original tracking safe-area parent is missing.");
                var safe = safeRoot.GetComponent<Zjcs.Official.WorldUI.WorldSafeArea>();
                if (!safe)
                {
                    safe = safeRoot.gameObject.AddComponent<Zjcs.Official.WorldUI.WorldSafeArea>();
                    safe.PaddingTop = assets.PaddingTop; safe.PaddingBottom = assets.PaddingBottom;
                    safe.DisableTopAdapt = assets.DisableTopAdapt; safe.DisableBottomAdapt = assets.DisableBottomAdapt;
                }
                way.SafeAreaRect = safe.GetComponent<RectTransform>();
                way.CameraOverride = worldCamera ? worldCamera : throw new ArgumentNullException(nameof(worldCamera));
                Activate(wayRoot, assets.WayParent);
                way.BindAndInitialize(); way.Init();
                handler = new DirectionGuiderDataHandler { MapClassId = mapClassId,
                    DirectionGuiderDataManager = Data, CreateProvider = CreateProvider };
                handler.Start();
                player = new PlayerDirectionGuiderItemProvider(Display, world);
                Display.Add(player);
            }
            catch { Dispose(); throw; }

            GameObject Mount(GameObject prefab, string parentPath, string name)
            {
                if (!prefab || !find(parentPath)) throw new InvalidOperationException("Original tracking parent/prefab is not bound: " + parentPath);
                var clone = UnityEngine.Object.Instantiate(prefab, inactive.transform, false);
                clone.name = name; clone.SetActive(false); roots.Add(clone);
                bindTree(clone);
                return clone;
            }
            void Activate(GameObject root, string path, bool active = true)
            {
                var parent = find(path);
                var previous = parent.Find(root.name);
                if (previous) previous.gameObject.SetActive(false);
                root.transform.SetParent(parent, false);
                if (previous) root.transform.SetSiblingIndex(previous.GetSiblingIndex());
                root.SetActive(active);
            }
        }

        IDirectionGuiderData CreateProvider(DirectionGuiderDataType type)
        {
            switch (type)
            {
                case DirectionGuiderDataType.MapItemGuiderData:
                    return new MapItemDirectionGuiderItemProvider { World = world, Panels = panels, DirectionGuiderDataManager = Data, DirectionGuiderDisplayManager = Display };
                case DirectionGuiderDataType.MapMonsterGuiderData:
                    return new MapMonsterDirectionGuiderItemProvider { World = world, Panels = panels, DirectionGuiderDataManager = Data, DirectionGuiderDisplayManager = Display };
                case DirectionGuiderDataType.MapPosListGuiderData:
                    return new MapPosListDirectionGuiderItemProvider { World = world, Panels = panels, DirectionGuiderDataManager = Data, DirectionGuiderDisplayManager = Display };
                case DirectionGuiderDataType.MapEntityInteractionGuiderData:
                    return new MapEntityInteractionDirectionGuiderItemProvider { World = world, Panels = panels, DirectionGuiderDataManager = Data, DirectionGuiderDisplayManager = Display };
                default: throw new ArgumentOutOfRangeException(nameof(type));
            }
        }
        void BindItem(ADirectionGuiderItemUIBase item)
        {
            bindTree(item.gameObject);
            item.Facts = world.Facts; item.CameraControlManager = camera; item.ResourceLoader = resources;
            if (item is MapItemDirectionGuiderItemUI resource) resource.ItemIconManager = icons;
            foreach (var component in item.GetComponentsInChildren<MonoBehaviour>(true))
                foreach (var field in component.GetType().GetFields(BindingFlags.Instance | BindingFlags.NonPublic | BindingFlags.Public))
                    if (field.FieldType == typeof(TrackingHeadSlot) && field.GetValue(component) is TrackingHeadSlot slot)
                        slot.Instantiate = (prefab, parent) => {
                            var root = UnityEngine.Object.Instantiate(prefab, inactive.transform, false);
                            root.SetActive(false); bindTree(root);
                            root.transform.SetParent(parent, false); root.SetActive(true); return root;
                        };
        }
        public void Tick() { if (!disposed) Display.LateUpdate(); }
        public void Dispose()
        {
            if (disposed) return; disposed = true;
            handler?.Stop();
            if (player != null) Display.Remove(player);
            foreach (var root in roots) if (root) root.SetActive(false);
            Display?.Stop(); if (ownsData) Data?.Stop();
            if (panels) UnityEngine.Object.Destroy(panels);
            foreach (var root in roots) if (root) UnityEngine.Object.Destroy(root);
            roots.Clear();
            if (inactive) UnityEngine.Object.Destroy(inactive);
        }
    }
}
