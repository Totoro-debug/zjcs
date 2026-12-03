using System;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Zjcs.Offline.World.NativeMap13;
using Zjcs.Official.World.NativeEnvironment;

namespace Zjcs.Presentation.World
{
    public interface IMainlineGroundLabels : IDisposable
    {
        void Bind(GameObject inactiveRoot);
        void Refresh();
    }

    internal sealed class MainlineGroundPresentation : IDisposable
    {
        private readonly RenderPipelineAsset pipeline;
        private readonly RenderPipelineAsset previousPipeline;
        private readonly RenderPipelineAsset previousQuality;
        private UniversalAdditionalCameraData addedCameraData;
        private MainlineWorldEnvironment environment;
        private IMainlineGroundLabels labels;
        private bool renderingReleased;

        public MainlineGroundPresentation(Camera camera, RenderPipelineAsset pipeline)
        {
            if (!camera || !pipeline)
                throw new ArgumentException("Original ground camera and render pipeline are required.");
            if (QualitySettings.activeColorSpace != ColorSpace.Linear)
                throw new InvalidOperationException("Original native ground requires the APK's Linear color space.");

            this.pipeline = pipeline;
            previousPipeline = GraphicsSettings.defaultRenderPipeline;
            previousQuality = QualitySettings.renderPipeline;
            try
            {
                GraphicsSettings.defaultRenderPipeline = pipeline;
                QualitySettings.renderPipeline = null;
                if (!camera.GetComponent<UniversalAdditionalCameraData>())
                    addedCameraData = camera.gameObject.AddComponent<UniversalAdditionalCameraData>();
                camera.GetUniversalAdditionalCameraData().SetRenderer(0);
            }
            catch
            {
                ReleaseRendering();
                throw;
            }
        }

        public void Bind(GameObject root, MainlineWorldEnvironment environment,
            IMainlineGroundLabels labels, bool bindRootLabels = true)
        {
            this.environment = environment;
            this.labels = labels;
            BindInstance(root, bindRootLabels);
        }

        public void BindPartition(GameObject instance) => BindInstance(instance, true);

        private void BindInstance(GameObject instance, bool includeLabels)
        {
            NativeMap13EnvironmentBinding.Bind(instance, environment);
            if (includeLabels) labels.Bind(instance);
        }

        public void Refresh()
        {
            environment?.Refresh();
            labels?.Refresh();
        }

        public void UnlockRegion(MapGroundRoot ground, Vector3 worldPosition)
        {
            var effect = ground.EnvEffect;
            if (!effect) throw new InvalidOperationException("Original region activation requires MapEnvEffect.");
            // Refresh the region state before starting the original light and visibility action.
            Refresh();
            effect.UnlockRegion(worldPosition);
        }

        public void ReleaseRendering()
        {
            if (renderingReleased) return;
            renderingReleased = true;
            if (addedCameraData) UnityEngine.Object.Destroy(addedCameraData);
            if (GraphicsSettings.defaultRenderPipeline == pipeline)
                GraphicsSettings.defaultRenderPipeline = previousPipeline;
            if (QualitySettings.renderPipeline == null)
                QualitySettings.renderPipeline = previousQuality;
        }

        public void Dispose()
        {
            try { labels?.Dispose(); }
            finally
            {
                labels = null;
                ReleaseRendering();
            }
        }
    }
}
