using System;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.UI;

namespace Zjcs.Official.MainlandUI
{
    public interface IMainlandFogServices
    {
        bool HasFightRoot { get; }
        Camera UiCamera { get; }
    }

    // Original FogMap camera callback and render pass, fixed source current source.
    public sealed class FogMap : MonoBehaviour
    {
        private static readonly ProfilingSampler sProfilingDrawMask = new ProfilingSampler("Draw Fog Mask");
        [SerializeField] private Image mFogImage;
        private Camera mUICam;
        private RenderTexture mMaskTexture;
        private CancellationTokenSource initCancellation;
        private int mFogMapShaderPropId, mFogMaskLayer;
        public IMainlandFogServices Services { get; set; }

        private void Awake()
        {
            mFogMapShaderPropId = Shader.PropertyToID("_MaskTex");
            mFogMaskLayer = LayerMask.NameToLayer("FogMask");
            if (mFogMaskLayer < 0) throw new InvalidOperationException("The original FogMask layer is required.");
        }
        private void OnEnable()
        {
            initCancellation = new CancellationTokenSource();
            Init(initCancellation.Token).Forget();
            RenderPipelineManager.beginCameraRendering += BeginCameraRendering;
        }
        private async UniTaskVoid Init(CancellationToken token)
        {
            if (mUICam) return;
            await UniTask.WaitUntil(() => !Services.HasFightRoot, (PlayerLoopTiming)8, token);
            mUICam = Services.UiCamera;
            mMaskTexture = RenderTexture.GetTemporary(Mathf.RoundToInt(mUICam.pixelWidth * .25f),
                Mathf.RoundToInt(mUICam.pixelHeight * .25f), 0, (RenderTextureFormat)16);
            mFogImage.material.SetTexture(mFogMapShaderPropId, mMaskTexture);
            ClearInitCancellation();
        }
        private void OnDisable()
        {
            ClearInitCancellation(); mUICam = null;
            if (mMaskTexture)
            {
                mFogImage.material.SetTexture(mFogMapShaderPropId, null);
                RenderTexture.ReleaseTemporary(mMaskTexture); mMaskTexture = null;
            }
            RenderPipelineManager.beginCameraRendering -= BeginCameraRendering;
        }
        private void ClearInitCancellation()
        { initCancellation?.Cancel(); initCancellation?.Dispose(); initCancellation = null; }
        private void BeginCameraRendering(ScriptableRenderContext context, Camera camera)
        {
            if (!mUICam || camera != mUICam) return;
            CommandBuffer command = CommandBufferPool.Get();
            using (new ProfilingScope(command, sProfilingDrawMask))
            {
                camera.TryGetCullingParameters(out ScriptableCullingParameters culling);
                culling.cullingMask = (uint)(1 << mFogMaskLayer);
                CullingResults visible = context.Cull(ref culling);
                command.SetRenderTarget(mMaskTexture);
                command.ClearRenderTarget(true, true, Color.white);
                command.SetViewProjectionMatrices(camera.worldToCameraMatrix, camera.projectionMatrix);
                context.ExecuteCommandBuffer(command); command.Clear();
                var filter = new FilteringSettings {
                    renderQueueRange = RenderQueueRange.all, layerMask = -1,
                    renderingLayerMask = uint.MaxValue, sortingLayerRange = SortingLayerRange.all
                };
                var sorting = new SortingSettings(camera) { criteria = (SortingCriteria)23 };
                var drawing = new DrawingSettings(new ShaderTagId("FogMask"), sorting) {
                    enableDynamicBatching = true, enableInstancing = false, perObjectData = 0
                };
                context.DrawRenderers(visible, ref drawing, ref filter);
            }
            context.ExecuteCommandBuffer(command); CommandBufferPool.Release(command);
        }
    }
}
