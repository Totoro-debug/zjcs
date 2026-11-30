using System;
using UnityEngine;
using Zjcs.Offline.HomeDecorationUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.HomeScreenUI;
using Object = UnityEngine.Object;

namespace Zjcs.Presentation.Home
{
    internal sealed class HomeSkinScreenController : IDisposable
    {
        readonly HomeHudView hud;
        OfflineHomeDecorationResources resources;
        HomeFeatureRuntime.DecorationScene scene;
        OfflineHomeDecorationWindow window;
        HomeSkinScreenLifetime lifetime;
        bool disposed;
        public bool IsOpen => !disposed && window != null && window.IsOpen;

        public HomeSkinScreenController(HomeFeatureRuntime host, HomeHudView hud, Transform canvas,
            IProfessionItemIconContext icons, IProfessionSoundHost sounds, IScreenAdaptService screen,
            Action<AudioClip, GameObject> postSound, int previewItemId = -1)
        {
            this.hud = hud ?? throw new ArgumentNullException(nameof(hud));
            if (!canvas) throw new ArgumentNullException(nameof(canvas));
            try {
                resources = new OfflineHomeDecorationResources();
                scene = host.CreateDecorationScene(hud, resources);
                var services = host.CreateDecorationServices(resources, scene);
                window = new OfflineHomeDecorationWindow(new OfflineHomeDecorationWindowBindings {
                    Canvas = canvas.GetComponent<Canvas>(), Fonts = resources.Fonts, LanguageFont = resources.Hud.defaultFont,
                    Localize = resources.Texts.Text, Screen = screen, Images = resources.Images,
                    Icons = resources.BindIcons(icons, services), Attachments = resources.Attachments,
                    SoundBanks = sounds, PostSound = postSound, Camera = scene.Camera.Rig.Manager, Input = scene.Camera.Input
                }, services, previewItemId: previewItemId);
                scene.Window = window;
                window.Closed += Dispose;
                var ticker = new GameObject("HomeDecorationSession");
                ticker.transform.SetParent(host.transform, false);
                lifetime = ticker.AddComponent<HomeSkinScreenLifetime>(); lifetime.Owner = this;
            } catch { Dispose(); throw; }
        }
        internal void Tick() => scene?.Tick();
        public void Close()
        {
            if (IsOpen) window.Panel.CloseBtn.onClick.Invoke();
        }
        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            try { if (window != null) { window.Closed -= Dispose; window.Dispose(); } }
            finally {
                try { scene?.Dispose(); }
                finally {
                    resources?.Dispose();
                    if (lifetime) { lifetime.Owner = null; Object.Destroy(lifetime.gameObject); }
                    hud.HomeSkinClosed(this);
                }
            }
        }
    }
}
