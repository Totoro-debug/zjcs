using System;
using System.Collections.Generic;
using Spine.Unity;
using UnityEngine;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.NativeSpine
{
    [DisallowMultipleComponent]
    public sealed class NativeSpineUiGraphicAdapter : MonoBehaviour, IProfessionAppearanceUILiteGraphic
    {
        [SerializeField] private SkeletonGraphic source;
        [SerializeField] private string skeletonDataName;
        public SkeletonGraphic Source => source ? source :
            throw new InvalidOperationException("Bind the original native UI skeleton before activation.");
        public string SkeletonDataName => !string.IsNullOrEmpty(skeletonDataName) ? skeletonDataName :
            throw new InvalidOperationException("Bind the original UI skeleton configuration identity.");
        public bool allowMultipleCanvasRenderers => Source.allowMultipleCanvasRenderers;
        public Texture mainTexture => Source.mainTexture;
        public Texture OverrideTexture { get => Source.OverrideTexture; set => Source.OverrideTexture = value; }
        public Dictionary<Texture, Texture> CustomTextureOverride => Source.CustomTextureOverride;
        public Texture[] TexturesMultipleCanvasRenderers => Source.TexturesMultipleCanvasRenderers.Items;
        public void UpdateMesh() => Source.UpdateMesh();
    }
}
