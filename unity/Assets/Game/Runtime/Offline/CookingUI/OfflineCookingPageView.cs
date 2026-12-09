using System;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Official.CookingUI;
using Zjcs.Official.HomeCountControlsUI;
using Zjcs.Official.HomeMainUiControls;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;

namespace Zjcs.Offline.CookingUI
{
    public sealed class OfflineCookingPageContext
    {
        public Func<OfflineCookingPageView, ICookingViewServices> CreateServices;
        public Func<OfflineCookingPageView, IProfessionItemIconContext> CreateItems;
        public IProfessionImageResourceLoader Images;
        public IProfessionSoundHost Sound;
        public IHomeCountColors CountColors;
        public IProfessionTipDotSystem TipDots;
        public TMP_FontAsset Font;
        public Func<string, string> LocalizeFallback;
        public Action<GameObject> BindNativeTree;
        public Action<AudioClip, GameObject> PostSound;
    }
    public sealed class OfflineCookingPageView : IDisposable
    {
        private GameObject page;
        private OfflineInactiveUiFactory factory;
        private OfflineCookingPageContext context;
        private IDisposable pageBinding, stagingBinding;
        private ItemIconAttachmentManager attachments;
        private bool closing;
        public OfflineCookingAssets Assets { get; private set; }
        public ICookingViewServices Services { get; private set; }
        public IProfessionItemIconContext Items { get; private set; }
        public OfflineNativeMaterialIcons Materials { get; private set; }
        public CookingPanel Panel => page ? page.GetComponentInChildren<CookingPanel>(true) : null;
        public void BindEmbedded(GameObject root, OfflineCookingAssets assets, OfflineCookingPageContext value)
        {
            if (context != null) throw new InvalidOperationException("Original cooking page is already bound.");
            if (!root || root.activeInHierarchy || !assets || value == null || value.CreateServices == null || value.CreateItems == null
                || value.Images == null || value.Sound == null || value.CountColors == null || value.TipDots == null || !value.Font || value.LocalizeFallback == null
                || value.BindNativeTree == null || value.PostSound == null)
                throw new ArgumentException("Bind the complete original cooking page before activation.");
            page = root; Assets = assets; context = value; closing = false;
            try {
                factory = new OfflineInactiveUiFactory(root.transform, "Inactive original cooking injection", BindTree);
                pageBinding = Register(root); stagingBinding = Register(factory.Staging);
                Materials = new OfflineNativeMaterialIcons(assets.IconConfig, id => assets.Item(id),
                    info => assets.Item(info.ClassId).ItemType, assets.TypePrefab, assets.IdPrefab, factory.Staging.transform,
                    (prefab, parent, reset, active) => Instantiate(prefab, parent, false, reset, active), assets.LightRed);
                Services = value.CreateServices(this) ?? throw new InvalidOperationException("Bind actual cooking transactions.");
                Items = value.CreateItems(this) ?? throw new InvalidOperationException("Bind actual cooking item icons.");
                attachments = new ItemIconAttachmentManager(value.Images, () => assets.AttachmentConfig, new GAction());
                BindTree(root);
                if (!Panel) throw new InvalidOperationException("The original cooking controller is absent.");
            }
            catch { Release(); throw; }
        }
        private string RawText(string key) => Assets.Texts.TryGetValue(key, out var value) ? value : context.LocalizeFallback(key);
        public string Localize(string key) => new WorldTextReplacer(RawText).ReplaceText(RawText(key));
        private IDisposable Register(GameObject root) => OfflineUiBindingModule.Register(root.transform, new OfflineUiBindings {
            Localize = Localize, Font = () => context.Font, Images = _ => context.Images,
            Pool = (scope, prefab, parent, world) => Instantiate(prefab, parent, world)
        });
        private void BindTree(GameObject root)
        {
            if (root.activeInHierarchy) throw new InvalidOperationException("Inject original cooking controls before activation.");
            context.BindNativeTree(root);
            foreach (var icon in root.GetComponentsInChildren<ItemIcon>(true)) icon.Bind(Items);
            foreach (var icon in root.GetComponentsInChildren<ItemIconCooking>(true)) icon.ConfigureCooking(Assets.Effect);
            foreach (var attachment in root.GetComponentsInChildren<ItemIconAttachment>(true)) attachment.Bind(attachments);
            foreach (var text in root.GetComponentsInChildren<TMP_Text>(true)) text.font = context.Font;
            foreach (var text in root.GetComponentsInChildren<WorldMultiLanguageText>(true)) {
                text.Localizer = Localize; text.FontProvider = () => context.Font;
            }
            foreach (var progress in root.GetComponentsInChildren<WorldItemProgress>(true)) progress.Compact = count => Items.Compact(count).ToString();
            foreach (var count in root.GetComponentsInChildren<SetCountSlider>(true)) count.GlobalColors = context.CountColors;
            foreach (var dot in root.GetComponentsInChildren<TipDotObject>(true)) dot.TipDotSystem = context.TipDots;
            foreach (var panel in root.GetComponentsInChildren<CookingPanel>(true)) panel.Configure(Services);
            foreach (var item in root.GetComponentsInChildren<CookingPanelItem>(true)) item.Configure(Services);
            foreach (var scroll in root.GetComponentsInChildren<LoopScrollRect>(true))
                scroll.DefaultPrefabSource.InstantiatePrefab = (prefab, parent, world) => Instantiate(prefab, parent, world);
            foreach (var sound in root.GetComponentsInChildren<UIClickSound>(true)) sound.AkEvent.InstanceHost = context.Sound;
            foreach (var sound in root.GetComponentsInChildren<WorldButtonSound>(true)) sound.Post = context.PostSound;
            foreach (var sound in root.GetComponentsInChildren<WorldPopupWindowSound>(true)) sound.Post = context.PostSound;
        }
        public GameObject Instantiate(GameObject prefab, Transform parent, bool world = false, bool reset = false, bool active = true)
        {
            if (factory == null || closing) throw new InvalidOperationException("The original cooking page is closing.");
            return factory.Create(prefab, parent, world, reset, active);
        }
        public void Dispose()
        {
            if (context == null || closing) return;
            if (page && page.activeInHierarchy) throw new InvalidOperationException("Close the original cooking window before releasing its page.");
            closing = true; Release();
        }
        private void Release()
        {
            (Services as IDisposable)?.Dispose();
            Materials?.Dispose(); Materials = null;
            attachments?.Dispose(); attachments = null;
            pageBinding?.Dispose(); stagingBinding?.Dispose(); pageBinding = stagingBinding = null;
            factory?.Dispose(); factory = null;
            page = null; Services = null; Items = null; Assets = null; context = null;
        }
    }
}
