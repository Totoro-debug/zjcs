using System;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Official.HomeCamera;
using Zjcs.Official.HomeDecorationUI;
using Zjcs.Official.HomeScreenUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Official.WorldUI;
using Object = UnityEngine.Object;
using ViewInput = Zjcs.Official.HomeCamera.IInputOperationModule;

namespace Zjcs.Offline.HomeDecorationUI
{
    public sealed class OfflineHomeDecorationWindowBindings
    {
        public Canvas Canvas;
        public FontAssetFontService Fonts;
        public TMP_FontAsset LanguageFont;
        public Func<string, string> Localize;
        public IScreenAdaptService Screen;
        public IProfessionImageResourceLoader Images;
        public IProfessionItemIconContext Icons;
        public IItemIconAttachmentManager Attachments;
        public Action<AudioClip, GameObject> PostSound;
        public IProfessionSoundHost SoundBanks;
        public ICameraControlManager Camera;
        public ViewInput Input;
    }

    // One native hierarchy/registration owns all three content controllers and
    // every row, tab and wearing attachment subsequently created by their pools.
    public sealed class OfflineHomeDecorationWindow : IDisposable
    {
        readonly OfflineHomeDecorationWindowBindings bindings;
        readonly OfflineHomeDecorationPanelServices services;
        IDisposable registration;
        GameObject inactiveRoot;
        bool disposed, closing;
        public GameObject Root { get; private set; }
        public HomeSkinPanel Panel { get; private set; }
        public bool IsOpen => !disposed && Root && Root.activeSelf;
        public event Action Closed;

        public OfflineHomeDecorationWindow(OfflineHomeDecorationWindowBindings bindings, OfflineHomeDecorationPanelServices services,
            GameObject prefab = null, int previewItemId = -1)
        {
            this.bindings = bindings ?? throw new ArgumentNullException(nameof(bindings));
            this.services = services ?? throw new ArgumentNullException(nameof(services));
            if (!bindings.Canvas || bindings.Fonts == null || !bindings.LanguageFont || bindings.Localize == null ||
                bindings.Screen == null || bindings.Images == null || bindings.Icons == null || bindings.Attachments == null ||
                bindings.PostSound == null || bindings.SoundBanks == null || bindings.Camera == null || bindings.Input == null)
                throw new ArgumentException("Bind actual decoration window services before activation.");
            try {
                inactiveRoot = new GameObject("InactiveHomeDecorationBindings", typeof(RectTransform));
                inactiveRoot.SetActive(false);
                inactiveRoot.transform.SetParent(bindings.Canvas.transform, false);
                Root = InstantiateBound(prefab ? prefab : Resources.Load<GameObject>("Home/Decoration/UI/HomeSkinPanel"),
                    bindings.Canvas.transform, false);
                registration = OfflineUiBindingModule.Register(Root.transform, new OfflineUiBindings {
                    Localize = bindings.Localize, Font = () => bindings.LanguageFont, Images = _ => bindings.Images,
                    Pool = (scope, source, parent, keepWorld) => InstantiateBound(source, parent, keepWorld)
                });
                Panel = Root.GetComponent<HomeSkinPanel>();
                if (!Panel || !Root.GetComponent<WorldPopupWindow>())
                    throw new InvalidOperationException("Use the complete original HomeSkinPanel popup hierarchy.");
                Root.AddComponent<OfflineHomeDecorationWindowLifetime>().Owner = this;
                Root.SetActive(true);
                Panel.Init(previewItemId);
                var popup = Root.GetComponent<WorldPopupWindow>();
                popup.WindowName = "HomeSkinPanel";
                popup.SetCanvasSortingOrder(bindings.Canvas.sortingOrder + 10);
                popup.Show();
            } catch { Dispose(); throw; }
        }

        GameObject InstantiateBound(GameObject prefab, Transform parent, bool keepWorld)
        {
            if (!prefab) throw new InvalidOperationException("Original decoration prefab is unavailable.");
            var root = Object.Instantiate(prefab, inactiveRoot.transform, false);
            root.SetActive(false);
            try { Bind(root); root.transform.SetParent(parent, keepWorld); return root; }
            catch { Object.Destroy(root); throw; }
        }
        void Bind(GameObject root)
        {
            foreach (var text in root.GetComponentsInChildren<TMP_Text>(true))
                if (text.font) bindings.Fonts.SetupFont(text.font);
            foreach (var text in root.GetComponentsInChildren<WorldMultiLanguageText>(true)) text.Localizer = bindings.Localize;
            foreach (var safe in root.GetComponentsInChildren<SafeArea>(true)) safe.ScreenAdaptService = bindings.Screen;
            foreach (var sound in root.GetComponentsInChildren<WorldButtonSound>(true)) sound.Post = bindings.PostSound;
            foreach (var sound in root.GetComponentsInChildren<WorldPopupWindowSound>(true)) sound.Post = bindings.PostSound;
            foreach (var sound in root.GetComponentsInChildren<UIClickSound>(true))
                if (sound.AkEvent != null) sound.AkEvent.InstanceHost = bindings.SoundBanks;
            foreach (var sound in root.GetComponentsInChildren<ButtonSound>(true))
                if (sound.ClickEvent != null) sound.ClickEvent.InstanceHost = bindings.SoundBanks;
            foreach (var sound in root.GetComponentsInChildren<PopupWindowSound>(true)) {
                if (sound.ShowSound != null) sound.ShowSound.InstanceHost = bindings.SoundBanks;
                if (sound.HideSound != null) sound.HideSound.InstanceHost = bindings.SoundBanks;
            }
            foreach (var icon in root.GetComponentsInChildren<ItemIcon>(true)) icon.Bind(bindings.Icons);
            foreach (var cell in root.GetComponentsInChildren<ItemIconAttachment>(true)) cell.Bind(bindings.Attachments);
            foreach (var progress in root.GetComponentsInChildren<WorldItemProgress>(true))
                progress.Compact = value => CultureNumberArg.Compact(value).ToString();
            foreach (var panel in root.GetComponentsInChildren<HomeSkinPanel>(true)) panel.Services = services;
            foreach (var view in root.GetComponentsInChildren<HomeViewController>(true)) {
                view.CameraControlManager = bindings.Camera; view.InputOperationModule = bindings.Input;
            }
            foreach (var tab in root.GetComponentsInChildren<HomeSkinMainTabItem>(true)) tab.Services = services;
            foreach (var tab in root.GetComponentsInChildren<HomeSkinFurnitureSubTabItem>(true)) tab.Services = services;
            foreach (var tab in root.GetComponentsInChildren<HomeSkinThemeSubTabItem>(true)) tab.Services = services;
            foreach (var tab in root.GetComponentsInChildren<HomeSkinEnvironmentSubTabItem>(true)) tab.Services = services;
            foreach (var item in root.GetComponentsInChildren<HomeSkinItem>(true)) item.Services = services;
            foreach (var content in root.GetComponentsInChildren<HomeSkinFurnitureContent>(true)) { content.Services = services; content.ViewConfig = services.ViewControlConfig; }
            foreach (var content in root.GetComponentsInChildren<HomeSkinThemeContent>(true)) { content.Services = services; content.ViewConfig = services.ViewControlConfig; }
            foreach (var content in root.GetComponentsInChildren<HomeSkinEnvironmentContent>(true)) { content.Services = services; content.ViewConfig = services.ViewControlConfig; }
            foreach (var scroll in root.GetComponentsInChildren<LoopScrollRect>(true))
                scroll.DefaultPrefabSource.InstantiatePrefab = InstantiateBound;
        }
        internal void LateUpdate() { if (!disposed) services.LateUpdate(); }
        // The original close button already waits for BackOriginal before the
        // scene's CloseWindow callback arrives here. External teardown is immediate.
        public void Close(GameObject owner)
        {
            if (owner != Root || disposed || closing) return;
            closing = true; Root.GetComponent<WorldPopupWindow>().Hide(Dispose);
        }
        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            if (Root) { Root.SetActive(false); Object.Destroy(Root); }
            registration?.Dispose(); registration = null;
            services.Dispose();
            if (inactiveRoot) Object.Destroy(inactiveRoot);
            inactiveRoot = null;
            Closed?.Invoke();
        }
    }
}
