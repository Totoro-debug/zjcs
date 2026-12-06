using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.World.Map13MiniMapWindows;

namespace Zjcs.Presentation.World
{
    // Same original BlurManager dimensions, capture and blur-pass implementation
    // used by the existing formal local windows; capture stays in this process.
    public sealed class MainlineMapTrackingBlurCapture : MonoBehaviour, IBlurManager
    {
        readonly List<RenderTexture> textures = new List<RenderTexture>();
        Material material;
        int width, height;
        public void Initialize(Material source)
        {
            if (!source) throw new ArgumentNullException(nameof(source));
            material = new Material(source); width = Screen.width / 13; height = Screen.height / 13;
        }
        public RenderTexture GetRenderTexture()
        { var texture = RenderTexture.GetTemporary(width,height); textures.Add(texture); return texture; }
        public void ReleaseRenderTexture(RenderTexture target)
        { if (target && textures.Remove(target)) RenderTexture.ReleaseTemporary(target); }
        public void TakeAShot(RenderTexture target) => StartCoroutine(Capture(target));
        IEnumerator Capture(RenderTexture target)
        {
            yield return new WaitForEndOfFrame();
            if (!textures.Contains(target)) yield break;
            var frame = RenderTexture.GetTemporary(Screen.width,Screen.height,0);
            var previous = RenderTexture.active;
            try { ScreenCapture.CaptureScreenshotIntoRenderTexture(frame); OfficialDungeonPopupMask.Blur(frame,target,material); }
            finally { RenderTexture.active = previous; RenderTexture.ReleaseTemporary(frame); }
        }
        void OnDestroy()
        {
            StopAllCoroutines(); foreach (var texture in textures) RenderTexture.ReleaseTemporary(texture); textures.Clear();
            if (material) Destroy(material);
        }
    }
}
