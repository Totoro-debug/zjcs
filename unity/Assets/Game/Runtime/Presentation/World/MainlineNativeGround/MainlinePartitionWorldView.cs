using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Zjcs.Offline.World.NativeEnvironment;
using Zjcs.Offline.World.NativeMap13;
using Zjcs.Offline.World.NativePartition;
using Zjcs.Official.World.NativeEnvironment;
using Zjcs.Official.World.NativeTerrain;
using Zjcs.Official.World.NativeTerrain.Common;

namespace Zjcs.Presentation.World
{
    public abstract class MainlinePartitionWorldView : MonoBehaviour, IDisposable
    {
        public MapGroundRoot GroundRoot { get; private set; }
        public bool IsReady { get; private set; }
        private NativeMap13AssetCatalog catalog;
        private IPartitionWorldContext<MapRegionStatus> context;
        private Action refreshEnvironment;
        private Action refreshLabels;
        private IDisposable labels;
        private RenderPipelineAsset previousPipeline, previousQuality;
        private UniversalAdditionalCameraData addedCameraData;
        private bool pipelineBound, disposed;

        protected static T Mount<T>(int mapId, Transform parent, Action<T> initialize) where T : MainlinePartitionWorldView
        {
            var host = new GameObject("Map" + mapId + " original native world");
            host.SetActive(false);
            host.transform.SetParent(parent, false);
            var view = host.AddComponent<T>();
            try
            {
                initialize(view);
                host.SetActive(true);
                view.StartCoroutine(view.LoadInitialPosition());
                return view;
            }
            catch
            {
                view.Dispose();
                Destroy(host);
                throw;
            }
        }

        protected void InitializePartition(int mapId, Camera camera, RenderPipelineAsset pipeline,
            NativeMap13AssetCatalog terrain, NativeMap13AssetCatalog scene, NativeMap13AssetCatalog environment,
            NativeMap13AssetCatalog labelCatalog, Action<GameObject> bindMap)
        {
            if (QualitySettings.activeColorSpace != ColorSpace.Linear)
                throw new InvalidOperationException("Original native ground requires the APK's Linear project color space.");
            previousPipeline = GraphicsSettings.defaultRenderPipeline;
            previousQuality = QualitySettings.renderPipeline;
            GraphicsSettings.defaultRenderPipeline = pipeline;
            QualitySettings.renderPipeline = null;
            pipelineBound = true;
            if (!camera.GetComponent<UniversalAdditionalCameraData>())
                addedCameraData = camera.gameObject.AddComponent<UniversalAdditionalCameraData>();
            camera.GetUniversalAdditionalCameraData().SetRenderer(0);

            catalog = ScriptableObject.CreateInstance<NativeMap13AssetCatalog>();
            catalog.hideFlags = HideFlags.DontSave;
            catalog.Bindings = Merge(terrain, scene, environment, labelCatalog);
            string groundName = "MapGround_" + mapId;
            var instance = Instantiate(scene.Load<GameObject>(
                "Assets/Partition/" + groundName + "/" + groundName + "_bare"), transform, false);
            GroundRoot = instance.GetComponent<MapGroundRoot>();
            if (!GroundRoot) throw new InvalidOperationException("Original bare prefab has no MapGroundRoot.");

            bindMap(instance);
            var controller = GroundRoot.PartitionController;
            controller.PartitionData = terrain.Load<PartitionData>("Assets/MonoBehaviour/partition_data");
            controller.Context = context;
            var loader = GetComponent<NativeMap13ResourceLoader>();
            controller.Loader.ResourceLoader = loader;
            controller.Loader.ServiceProvider = loader;
            controller.Loader.IsCameraReady = () => camera != null && camera.enabled;
            controller.Loader.IsOtherGameRunning = () => false;
        }

        protected void BindWorld<T>(GameObject root, T environment, Action refreshEnvironment,
            IDisposable labels, Action<GameObject> bindLabels, Action refreshLabels, bool bindRootLabels)
            where T : IPartitionWorldContext<MapRegionStatus>, IMapEnvironmentServices<MapGroundRoot, MapEnvData>
        {
            context = environment;
            this.refreshEnvironment = refreshEnvironment;
            this.refreshLabels = refreshLabels;
            this.labels = labels;
            NativeMap13EnvironmentBinding.Bind(root, environment);
            if (bindRootLabels) bindLabels(root);

            var resources = gameObject.AddComponent<NativeMap13ResourceLoader>();
            resources.Catalog = catalog;
            resources.BindInstance = child =>
            {
                NativeMap13EnvironmentBinding.Bind(child, environment);
                bindLabels(child);
            };
        }

        private static NativeMap13AssetCatalog.Binding[] Merge(params NativeMap13AssetCatalog[] sources)
        {
            var values = new Dictionary<string, NativeMap13AssetCatalog.Binding>(StringComparer.Ordinal);
            foreach (NativeMap13AssetCatalog source in sources)
                foreach (NativeMap13AssetCatalog.Binding binding in source.Bindings)
                {
                    if (binding == null || binding.Asset == null || string.IsNullOrWhiteSpace(binding.OfficialPath))
                        throw new InvalidOperationException("Original map native resource binding is malformed.");
                    if (values.TryGetValue(binding.OfficialPath, out var previous))
                    {
                        if (previous.Asset != binding.Asset)
                            throw new InvalidOperationException("Different original map assets share a resource path: " + binding.OfficialPath);
                        continue;
                    }
                    values.Add(binding.OfficialPath, binding);
                }
            return values.Values.ToArray();
        }

        private IEnumerator LoadInitialPosition()
        {
            yield return GroundRoot.PartitionController.LoadByPlayerPos();
            IsReady = GroundRoot.PartitionController.Loader.IsPosReady(context.PlayerWorldPosition);
        }

        public void RefreshState()
        {
            if (disposed) return;
            refreshEnvironment?.Invoke();
            refreshLabels?.Invoke();
        }

        public void UnlockRegion(Vector3 worldPosition)
        {
            RefreshState();
            GroundRoot.EnvEffect.UnlockRegion(worldPosition);
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            IsReady = false;
            StopAllCoroutines();
            try { ReleaseMap(); }
            finally { ReleaseWorldView(); }
        }

        protected virtual void ReleaseMap() { }

        private void ReleaseWorldView()
        {
            if (GroundRoot)
            {
                if (gameObject.activeInHierarchy)
                {
                    var controller = GroundRoot.PartitionController;
                    controller.StopAllCoroutines();
                    controller.Loader.ReleaseOfflineAssets();
                }
                GroundRoot.gameObject.SetActive(false);
            }
            if (pipelineBound)
            {
                GraphicsSettings.defaultRenderPipeline = previousPipeline;
                QualitySettings.renderPipeline = previousQuality;
                pipelineBound = false;
            }
            if (addedCameraData) Destroy(addedCameraData);
        }

        protected void OnDestroy()
        {
            Dispose();
            labels?.Dispose();
            if (catalog) Destroy(catalog);
        }
    }
}
