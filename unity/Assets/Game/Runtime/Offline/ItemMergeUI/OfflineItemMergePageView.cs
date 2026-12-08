using System;
using System.Collections.Generic;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.HomeCurrencyUI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Official.ItemMergeUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;

namespace Zjcs.Offline.ItemMergeUI
{
    public sealed class OfflineItemMergePageContext
    {
        public Func<OfflineItemMergePageView, IItemMergeViewServices> CreateServices;
        public Func<OfflineItemMergePageView, IProfessionItemIconContext> CreateItems;
        public Func<OfflineItemMergePageView, IProfessionUpgradeBindings> CreateCosts;
        public IProfessionImageResourceLoader Images;
        public IProfessionSoundHost Sound;
        public OfflineHomeCurrencyWindows Windows;
        public Canvas StackingOwner;
        public TMP_FontAsset Font;
        public Func<string, string> LocalizeFallback;
        public Action<GameObject> BindNativeTree;
        public Action<AudioClip, GameObject> PostSound;
    }

    // Binds the original child page inside its owning furnace hierarchy. This
    // module does not replace the original parent window or its other tabs.
    public sealed class OfflineItemMergePageView : IDisposable
    {
        private OfflineItemMergePageContext context;
        private GameObject page, staging;
        private IDisposable pageBinding, stagingBinding;
        private readonly Dictionary<GameObject, IDisposable> targets = new Dictionary<GameObject, IDisposable>();
        private bool closing;
        public OfflineItemMergeAssets Assets { get; private set; }
        public IItemMergeViewServices Services { get; private set; }
        public IProfessionItemIconContext Items { get; private set; }
        public IProfessionUpgradeBindings Costs { get; private set; }
        public OfflineNativeMaterialIcons Materials { get; private set; }
        private ItemIconAttachmentManager attachments;
        public MergePanel Panel => page ? page.GetComponent<MergePanel>() : null;
        public event Action Released;

        public void BindEmbedded(GameObject root, OfflineItemMergeAssets assets, OfflineItemMergePageContext value)
        {
            if (context != null) throw new InvalidOperationException("Original merge page is already bound.");
            if (!root || root.activeInHierarchy || !assets || value == null || value.CreateServices == null
                || value.CreateItems == null || value.CreateCosts == null || value.Images == null || !assets.AttachmentConfig
                || value.Sound == null || value.Windows == null || !value.Font || value.LocalizeFallback == null
                || value.BindNativeTree == null || value.PostSound == null)
                throw new ArgumentException("Bind the complete original merge page before activation.");
            page = root; Assets = assets; context = value; closing = false;
            try {
                staging = new GameObject("Inactive original merge injection", typeof(RectTransform));
                staging.SetActive(false); staging.transform.SetParent(root.transform, false);
                pageBinding = Register(root); stagingBinding = Register(staging);
                Services = value.CreateServices(this) ?? throw new InvalidOperationException("Bind actual merge transactions.");
                Items = value.CreateItems(this) ?? throw new InvalidOperationException("Bind actual merge item icons.");
                attachments = new ItemIconAttachmentManager(value.Images, () => assets.AttachmentConfig, new GAction());
                Materials = new OfflineNativeMaterialIcons(assets.IconConfig, id => assets.Item(id),
                    item => assets.Item(item.ClassId).ItemType, assets.TypePrefab, assets.IdPrefab, staging.transform,
                    (prefab, parent, reset, active) => Instantiate(prefab, parent, false, reset, active), assets.LightRed);
                Costs = value.CreateCosts(this) ?? throw new InvalidOperationException("Bind actual merge material costs.");
                value.Windows.WindowClosed += OnWindowClosed;
                BindTree(root);
                if (!Panel) throw new InvalidOperationException("The embedded original merge controller is absent.");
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
            if (root.activeInHierarchy) throw new InvalidOperationException("Inject native merge controls before activation.");
            context.BindNativeTree(root);
            foreach (var icon in root.GetComponentsInChildren<ItemIcon>(true)) icon.Bind(Items);
            foreach (var attachment in root.GetComponentsInChildren<ItemIconAttachment>(true)) attachment.Bind(attachments);
            foreach (var text in root.GetComponentsInChildren<TMP_Text>(true)) text.font = context.Font;
            foreach (var text in root.GetComponentsInChildren<WorldMultiLanguageText>(true)) {
                text.Localizer = Localize; text.FontProvider = () => context.Font;
            }
            foreach (var progress in root.GetComponentsInChildren<WorldItemProgress>(true)) progress.Compact = count => Items.Compact(count).ToString();
            foreach (var item in root.GetComponentsInChildren<PlayerUseItemContent>(true)) item.Configure(Costs);
            foreach (var panel in root.GetComponentsInChildren<MergePanel>(true)) panel.Configure(Services);
            foreach (var panel in root.GetComponentsInChildren<MergeDetailPanel>(true)) panel.Configure(Services);
            foreach (var dialog in root.GetComponentsInChildren<ComposeTargetDialog>(true)) dialog.Configure(Services);
            foreach (var item in root.GetComponentsInChildren<ComposeTargetPanelListItem>(true)) item.Configure(Services);
            foreach (var scroll in root.GetComponentsInChildren<LoopScrollRectMulti>(true))
                scroll.InstantiatePrefab = (prefab, parent, world) => Instantiate(prefab, parent, world);
            foreach (var sound in root.GetComponentsInChildren<UIClickSound>(true)) sound.AkEvent.InstanceHost = context.Sound;
            foreach (var sound in root.GetComponentsInChildren<WorldButtonSound>(true)) sound.Post = context.PostSound;
            foreach (var sound in root.GetComponentsInChildren<WorldPopupWindowSound>(true)) sound.Post = context.PostSound;
        }
        public GameObject Instantiate(GameObject prefab, Transform parent, bool world = false, bool reset = false, bool active = true)
        {
            if (!staging || closing) throw new InvalidOperationException("The original merge page is closing.");
            var root = UnityEngine.Object.Instantiate(prefab, staging.transform, false);
            try {
                BindTree(root); root.transform.SetParent(parent, world);
                if (reset) { root.transform.localPosition = Vector3.zero; root.transform.localRotation = Quaternion.identity; root.transform.localScale = Vector3.one; }
                root.SetActive(active); return root;
            }
            catch { UnityEngine.Object.Destroy(root); throw; }
        }
        public void PopupTargets(Action<ComposeTargetDialog> initialize)
        {
            if (context == null || closing) throw new InvalidOperationException("The original merge page is closed.");
            context.Windows.Popup(Assets.TargetDialog, Localize, root => {
                targets.Add(root, Register(root)); BindTree(root);
            }, root => initialize(root.GetComponent<ComposeTargetDialog>()), context.StackingOwner);
        }
        public void CloseTargets()
        {
            if (context == null) return;
            foreach (var root in new List<GameObject>(targets.Keys)) context.Windows.Close(root);
        }
        private void OnWindowClosed(GameObject root)
        {
            if (targets.TryGetValue(root, out var binding)) { binding.Dispose(); targets.Remove(root); }
            if (closing && targets.Count == 0) Release();
        }
        public void Dispose()
        {
            if (context == null || closing) return;
            if (page && page.activeInHierarchy) throw new InvalidOperationException("Close the original furnace window before releasing its merge page.");
            closing = true; CloseTargets();
            if (targets.Count == 0) Release();
        }
        private void Release()
        {
            if (context == null) return;
            context.Windows.WindowClosed -= OnWindowClosed;
            (Services as IDisposable)?.Dispose();
            Materials?.Dispose(); Materials = null;
            attachments?.Dispose(); attachments = null;
            foreach (var binding in targets.Values) binding.Dispose(); targets.Clear();
            pageBinding?.Dispose(); stagingBinding?.Dispose(); pageBinding = stagingBinding = null;
            if (staging) UnityEngine.Object.Destroy(staging);
            page = staging = null; Services = null; Items = null; Costs = null; context = null; Assets = null;
            Released?.Invoke();
        }
    }
}
