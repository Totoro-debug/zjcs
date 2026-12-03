using System;
using TMPro;
using UnityEngine;
using UnityEngine.Rendering;
using Zjcs.Offline.World;
using Zjcs.Official.World.NativeEnvironment;
using Zjcs.Official.World.NativeMap14Labels;

namespace Zjcs.Presentation.World
{
    /// <summary>Loads an original non-partitioned ground with dependencies bound before Awake.</summary>
    public sealed class MainlineNativeGround : IDisposable
    {
        private readonly GameObject root;
        private readonly MapGroundRoot ground;
        private readonly MainlineGroundPresentation presentation;
        private bool disposed;

        public MainlineNativeGround(Transform parent, GameObject prefab, Camera camera,
            IMainlineWorldGroundState state, Map14LabelData data, MapEnvData environmentData,
            RenderPipelineAsset pipeline, TMP_FontAsset font, Func<int, bool> regionTimeReached,
            IMapRegionTime regionTime = null)
        {
            if (!prefab || !camera || data == null || !pipeline)
                throw new ArgumentException("Original ground, camera, region data and pipeline are required.");
            root = new GameObject("Official Map" + data.mapClassId + " native ground");
            root.SetActive(false);
            root.transform.SetParent(parent, false);
            try
            {
                presentation = new MainlineGroundPresentation(camera, pipeline);
                GameObject instance = UnityEngine.Object.Instantiate(prefab, root.transform, false);
                ground = instance.GetComponent<MapGroundRoot>();
                if (!ground) throw new InvalidOperationException("The original native prefab has no MapGroundRoot.");
                var environment = new MainlineWorldEnvironment(ground, environmentData, state,
                    data, data.ReadRegions(data.regions, row => row.ClassId, row => row.Region), progressBeforeActivation: true);
                var labels = new MainlineWorldLabels(data, state, font, regionTimeReached, regionTime);
                presentation.Bind(instance, environment, labels);
                root.SetActive(true);
            }
            catch { Dispose(); throw; }
        }

        public void Refresh()
        {
            if (!disposed) presentation.Refresh();
        }

        public void UnlockRegion(Vector3 worldPosition)
        {
            if (disposed) throw new ObjectDisposedException(nameof(MainlineNativeGround));
            presentation.UnlockRegion(ground, worldPosition);
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            // OnDisable releases subscriptions while the bound services are alive.
            try
            {
                if (root)
                {
                    root.SetActive(false);
                    UnityEngine.Object.Destroy(root);
                }
            }
            finally { presentation?.Dispose(); }
        }
    }
}
