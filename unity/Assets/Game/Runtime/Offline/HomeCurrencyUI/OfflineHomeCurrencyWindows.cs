using System;
using System.Collections;
using System.Collections.Generic;
using TMPro;
using UnityEngine;
using Zjcs.Official.HomeCountControlsUI;
using Zjcs.Official.HomeCurrencyWindowsUI;
using Zjcs.Official.HomeScreenUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Object = UnityEngine.Object;

namespace Zjcs.Offline.HomeCurrencyUI
{
    public sealed class OfflineHomeCurrencyWindowBindings
    {
        public Canvas Canvas;
        public MonoBehaviour CoroutineHost;
        public ITopBarManager TopBar;
        public GameObject BlurMaskPrefab;
        public IWorldWindowBlurManager BlurManager;
        public FontAssetFontService Fonts;
        public IScreenAdaptService Screen;
        public IProfessionItemIconContext Icons;
        public Action<AudioClip, GameObject> PostSound;
    }

    // Owns the local WindowManager/resource boundary. Layouts, controls, pooling
    // callbacks, masks and animation clips remain those of the selected client.
    public sealed class OfflineHomeCurrencyWindows : IProfessionWindowService, IHomeCountColors, IDisposable
    {
        private sealed class Window
        {
            public GameObject Root, Mask, Parent;
            public IDisposable Binding;
            public Coroutine Preparation;
            public Action<GameObject> InitializeAfterActivation;
            public FontAssetFontService Fonts;
            public Func<string, string> Localize;
            public Canvas StackingOwner;
            public bool Closing;
        }

        private readonly OfflineHomeCurrencyWindowBindings bindings;
        private readonly OfflineHomeCurrencyAssets assets;
        private readonly IHomeCurrencyWindowServices services;
        private readonly OfflineProfessionImageResourceLoader images;
        private readonly ItemIconAttachmentManager attachments;
        private readonly GameObjectPool<ItemIcon> icons;
        private readonly GameObject poolRoot;
        private readonly IDisposable poolBinding;
        private readonly List<Window> windows = new List<Window>();
        private readonly int initialSortingOrder;
        private int currentSortingOrder;
        private RectTransform defaultIconTransform;
        private bool disposed;

        public event Action<GameObject> WindowOpened;
        public event Action<GameObject> WindowClosed;
        public event Action<GameObject> WindowClosing;
        public int WindowCount => windows.Count;

        public OfflineHomeCurrencyWindows(OfflineHomeCurrencyWindowBindings bindings,
            IHomeCurrencyWindowServices services, OfflineHomeCurrencyAssets assets = null)
        {
            this.bindings = bindings ?? throw new ArgumentNullException(nameof(bindings));
            this.services = services ?? throw new ArgumentNullException(nameof(services));
            this.assets = assets ?? OfflineHomeCurrencyAssets.LoadDefault();
            if (!bindings.Canvas || !bindings.CoroutineHost || !bindings.BlurMaskPrefab ||
                bindings.TopBar == null || bindings.BlurManager == null || bindings.Fonts == null ||
                bindings.Screen == null || bindings.Icons == null || bindings.PostSound == null)
                throw new ArgumentException("Original currency-window services must be bound before activation.");
            initialSortingOrder = currentSortingOrder = bindings.Canvas.sortingOrder;
            images = new OfflineProfessionImageResourceLoader(this.assets.images);
            attachments = new ItemIconAttachmentManager(images, () => this.assets.attachmentConfig, new GAction());
            poolRoot = new GameObject("HomeCurrencyWindowPools", typeof(RectTransform));
            poolRoot.transform.SetParent(bindings.Canvas.transform, false);
            poolBinding = Register(poolRoot);
            icons = new GameObjectPool<ItemIcon>(poolRoot.transform, (slot, _, active) =>
            {
                var root = InstantiateBound(this.assets.itemIconPrefab, slot, false);
                if (active) root.SetActive(true);
                return root;
            }, "HomeCurrencyItemIconDefault");
        }

        public QuickBuyDialog ShowQuickBuy(int itemId, long requireCount = 0, bool isLimitByRes = true,
            Action onCancel = null, bool showMax = false)
        {
            QuickBuyDialog dialog = null;
            Create(assets.quickBuyPrefab, root =>
            {
                dialog = root.GetComponent<QuickBuyDialog>();
                dialog.Init(itemId, requireCount, isLimitByRes, onCancel, showMax);
            });
            return dialog;
        }

        public PayMoneyChangeDialog ShowExchange(long count = 0)
        {
            PayMoneyChangeDialog dialog = null;
            Create(assets.payChangePrefab, root =>
            {
                dialog = root.GetComponent<PayMoneyChangeDialog>();
                dialog.Init(count);
            });
            return dialog;
        }

        public WorldConfirmDialog ShowConfirm(string key, object[] args, Action confirm, Action cancel = null)
        {
            WorldConfirmDialog dialog = null;
            Create(OfficialPartnerConfirmAssetCatalog.LoadDefault().Prefab, root =>
            {
                dialog = root.GetComponent<WorldConfirmDialog>();
                dialog.CloseWindow = () => Close(root);
                dialog.Init(key, args, confirm, cancel);
            });
            return dialog;
        }

        public void PopupConfirm(Action<WorldConfirmDialog> initialize)
            => PopupConfirm(OfficialPartnerConfirmAssetCatalog.LoadDefault().Prefab, null, initialize);

        public void PopupConfirm(GameObject prefab, Func<string, string> localize, Action<WorldConfirmDialog> initialize)
        {
            Create(prefab, root =>
            {
                if (localize != null)
                    foreach (var text in root.GetComponentsInChildren<WorldMultiLanguageText>(true)) text.Localizer = localize;
                var dialog = root.GetComponent<WorldConfirmDialog>();
                dialog.CloseWindow = () => Close(root);
                initialize(dialog);
            });
        }

        public GameObject Popup(GameObject prefab, Func<string, string> localize, Action<GameObject> initialize)
            =>Popup(prefab,localize,null,initialize);

        public GameObject Popup(GameObject prefab, Func<string, string> localize, Action<GameObject> bindBeforeActivation,
            Action<GameObject> initialize, Canvas stackingOwner = null)
            => Create(prefab, root => {
                if (localize != null)
                    foreach (var text in root.GetComponentsInChildren<WorldMultiLanguageText>(true)) text.Localizer = localize;
                bindBeforeActivation?.Invoke(root);
            }, initialize ?? throw new ArgumentNullException(nameof(initialize)), true, stackingOwner, localize: localize);

        public GameObject PopupWithoutMask(GameObject prefab, Func<string, string> localize,
            Action<GameObject> bindBeforeActivation, Action<GameObject> initialize, Canvas stackingOwner = null)
        {
            var original = prefab ? prefab.GetComponent<WorldPopupWindow>() : null;
            if (!original || original.MaskType != 0)
                throw new ArgumentException("Use the original window's explicit None mask configuration.", nameof(prefab));
            return Create(prefab, root => {
                if (localize != null)
                    foreach (var text in root.GetComponentsInChildren<WorldMultiLanguageText>(true)) text.Localizer = localize;
                bindBeforeActivation?.Invoke(root);
            }, initialize ?? throw new ArgumentNullException(nameof(initialize)), true, stackingOwner, withoutMask: true, localize: localize);
        }

        // Native loop lists borrow inactive content and inject its task/profile
        // services before activation. Keep shared controls and fonts within the
        // owning popup's lifetime, including its normal closing animation.
        public GameObject InstantiateWindowContent(GameObject windowRoot, GameObject prefab, Transform parent,
            bool keepWorld, Action<GameObject> bindBeforeActivation)
        {
            if (disposed) throw new ObjectDisposedException(nameof(OfflineHomeCurrencyWindows));
            if (bindBeforeActivation == null) throw new ArgumentNullException(nameof(bindBeforeActivation));
            var window = windows.Find(value => value.Root == windowRoot);
            if (window == null || !windowRoot)
                throw new InvalidOperationException("Original content requires its live owning popup.");
            if (!parent || (parent != windowRoot.transform && !parent.IsChildOf(windowRoot.transform)))
                throw new ArgumentException("Original content must remain under its owning popup.", nameof(parent));
            var root = InstantiateBound(prefab, parent, keepWorld, window.Fonts);
            foreach (var text in root.GetComponentsInChildren<WorldMultiLanguageText>(true)) text.Localizer = window.Localize;
            try { bindBeforeActivation(root); return root; }
            catch { Object.Destroy(root); throw; }
        }

        private IDisposable Register(GameObject root) => OfflineUiBindingModule.Register(root.transform,
            new OfflineUiBindings {
                Localize = assets.Text, Font = () => OfflineHomeHudAssets.LoadDefault().defaultFont,
                Images = _ => images,
                Pool = (scope, prefab, parent, keepWorld) => InstantiateBound(prefab, parent, keepWorld)
            });

        private GameObject InstantiateBound(GameObject prefab, Transform parent, bool keepWorld, FontAssetFontService fonts = null)
        {
            var staging = new GameObject("InactiveCurrencyBindings", typeof(RectTransform));
            staging.SetActive(false);
            staging.transform.SetParent(bindings.Canvas.transform, false);
            try
            {
                var root = Object.Instantiate(prefab, staging.transform, keepWorld);
                root.SetActive(false);
                Bind(root, fonts ?? bindings.Fonts);
                root.transform.SetParent(parent, keepWorld);
                return root;
            }
            finally { Object.Destroy(staging); }
        }

        private void Bind(GameObject root, FontAssetFontService fonts)
        {
            foreach (var text in root.GetComponentsInChildren<TMP_Text>(true))
                if (text.font) fonts.SetupFont(text.font);
            foreach (var text in root.GetComponentsInChildren<WorldMultiLanguageText>(true)) text.Localizer = assets.Text;
            foreach (var safe in root.GetComponentsInChildren<SafeArea>(true)) safe.ScreenAdaptService = bindings.Screen;
            foreach (var sound in root.GetComponentsInChildren<WorldButtonSound>(true)) sound.Post = bindings.PostSound;
            foreach (var sound in root.GetComponentsInChildren<WorldPopupWindowSound>(true)) sound.Post = bindings.PostSound;
            foreach (var icon in root.GetComponentsInChildren<ItemIcon>(true)) icon.Bind(bindings.Icons);
            foreach (var cell in root.GetComponentsInChildren<ItemIconAttachment>(true)) cell.Bind(attachments);
            foreach (var progress in root.GetComponentsInChildren<WorldItemProgress>(true))
                progress.Compact = value => CultureNumberArg.Compact(value).ToString();
            foreach (var control in root.GetComponentsInChildren<SetCountSlider>(true)) control.GlobalColors = this;
            foreach (var bar in root.GetComponentsInChildren<TopBarHandler>(true)) bar.Bind(bindings.TopBar);
            foreach (var cost in root.GetComponentsInChildren<PlayerCostMoneyContent>(true)) cost.Services = services;
            foreach (var quick in root.GetComponentsInChildren<QuickBuyDialog>(true)) quick.Services = services;
            foreach (var pay in root.GetComponentsInChildren<PayMoneyChangeDialog>(true)) pay.Services = services;
        }

        private GameObject Create(GameObject prefab, Action<GameObject> initialize, Action<GameObject> afterActivation = null, bool isolatedFonts = false, Canvas stackingOwner = null, bool withoutMask = false, Func<string, string> localize = null)
        {
            if (disposed) throw new ObjectDisposedException(nameof(OfflineHomeCurrencyWindows));
            var window = new Window { InitializeAfterActivation = afterActivation, StackingOwner = stackingOwner, Localize = localize ?? assets.Text };
            windows.Add(window);
            try
            {
                // Independently recovered popup closures can contain distinct TMP
                // assets with the same original name. Keep the original font
                // service's name-keyed handles within this popup's own lifetime.
                if (isolatedFonts) { window.Fonts = OfflineHomeHudAssets.LoadDefault().CreateFontService(); window.Fonts.Initialize(); }
                window.Root = InstantiateBound(prefab, bindings.Canvas.transform, false, window.Fonts);
                window.Binding = Register(window.Root);
                initialize(window.Root);
                var popup = window.Root.GetComponent<WorldPopupWindow>();
                popup.SetMaskClickAction(() => Close(window.Root));
                WorldWindowBlurMask mask = null;
                if (!withoutMask) {
                    window.Mask = InstantiateBound(bindings.BlurMaskPrefab, bindings.Canvas.transform, false);
                    mask = window.Mask.GetComponent<WorldWindowBlurMask>();
                    if (!mask || mask.MaskType != 3)
                        throw new InvalidOperationException("Original currency popup requires its selected blur mask.");
                    mask.BlurManager = bindings.BlurManager;
                }
                else if (popup.WindowType == 2) {
                    // Original dialog strategy attaches to the last panel that
                    // can own children; another dialog is never its parent.
                    for (int index = windows.Count - 1; index >= 0; index--)
                        if (windows[index] != window && windows[index].Root &&
                            windows[index].Root.GetComponent<WorldPopupWindow>().WindowType == 1) {
                            window.Parent = windows[index].Root; break;
                        }
                }
                window.Preparation = bindings.CoroutineHost.StartCoroutine(Prepare(window, popup, mask));
                return window.Root;
            }
            catch { Destroy(window); throw; }
        }

        private IEnumerator Prepare(Window window, WorldPopupWindow popup, WorldWindowBlurMask mask)
        {
            if (mask) yield return mask.Prepare(popup, false);
            else yield return null;
            if (!windows.Contains(window)) yield break;
            window.Root.SetActive(true);
            try { window.InitializeAfterActivation?.Invoke(window.Root); }
            catch { window.Preparation = null; Destroy(window); throw; }
            window.InitializeAfterActivation = null;
            foreach (var button in window.Root.GetComponentsInChildren<CloseWindowBtn>(true)) button.Init(this);
            // Selected WindowContainer.OnWindowShowing assigns sorting only after
            // activation. First activation otherwise restores the prefab Canvas values.
            Action<WorldPopupWindow> showing = null;
            showing = shown =>
            {
                shown.OnShowing -= showing;
                HomeNativeWindowOrder.Show(bindings.Canvas, shown);
                // A formal main panel may own a separate root Canvas (the
                // character scaler does). Its child dialog still stacks above
                // that operator before the original mask is attached.
                if (window.StackingOwner && shown.Canvas.sortingOrder <= window.StackingOwner.sortingOrder)
                    shown.SetCanvasSortingOrder(window.StackingOwner.sortingOrder + 10);
                currentSortingOrder = shown.Canvas.sortingOrder;
                if (mask) mask.AttachToWindow(shown);
            };
            popup.OnShowing += showing;
            popup.Show();
            window.Preparation = null;
            WindowOpened?.Invoke(window.Root);
        }

        public void Close(GameObject root)
        {
            var window = windows.Find(value => value.Root == root);
            if (window == null || window.Closing) return;
            window.Closing = true;
            WindowClosing?.Invoke(root);
            RestoreSortingOrder();
            if (window.Preparation != null) { Destroy(window); return; }
            root.GetComponent<WorldPopupWindow>().Hide(() => Destroy(window));
        }

        public void CloseExchange()
        {
            for (int index = windows.Count - 1; index >= 0; index--)
                if (windows[index].Root && windows[index].Root.GetComponent<PayMoneyChangeDialog>())
                    Close(windows[index].Root);
        }

        private void Destroy(Window window)
        {
            if (!windows.Remove(window)) return;
            if (!ReferenceEquals(window.Root, null)) {
                var children = windows.FindAll(value => ReferenceEquals(value.Parent, window.Root));
                for (int index = children.Count - 1; index >= 0; index--) Close(children[index].Root);
            }
            RestoreSortingOrder();
            if (window.Preparation != null) bindings.CoroutineHost.StopCoroutine(window.Preparation);
            window.Preparation = null;
            if (window.Mask)
            {
                window.Mask.GetComponent<WorldWindowMask>().UnattachToWindow();
                Object.Destroy(window.Mask);
            }
            var root = window.Root;
            if (root) { root.SetActive(false); Object.Destroy(root); }
            window.Binding?.Dispose();
            window.Fonts?.Dispose();
            WindowClosed?.Invoke(root);
        }

        // Selected WindowContainer.Close resets to the last remaining window,
        // or its initial Canvas order. Unrelated frame/border canvases do not
        // participate in the window sequence.
        private void RestoreSortingOrder()
        {
            currentSortingOrder = initialSortingOrder;
            foreach (var window in windows)
                if (!window.Closing && window.Root)
                    currentSortingOrder = window.Root.GetComponent<WorldPopupWindow>().Canvas.sortingOrder;
        }

        public ItemIcon GetIcon(HomeCurrencyWindowItemInfo item, Transform slot)
        {
            if (disposed) throw new ObjectDisposedException(nameof(OfflineHomeCurrencyWindows));
            if (item.Id != assets.MoneyId && item.Id != assets.DiamonId && item.Id != assets.FlareStarId && assets.QuickBuyGroups.GetGroup(item.Id) == null)
                throw new InvalidOperationException("The selected item is outside the bound currency and quick-buy group icons.");
            var icon = icons.Borrow(slot);
            // Selected ItemIconManager.ResetIconGo, with one verified default pool.
            icon.SetUIGray(false);
            var rect = icon.GetComponent<RectTransform>();
            if (defaultIconTransform) CopyRectTransform(rect, defaultIconTransform);
            else
            {
                defaultIconTransform = new GameObject("CurrencyIconDefaultTransform", typeof(RectTransform)).GetComponent<RectTransform>();
                defaultIconTransform.SetParent(poolRoot.transform, false);
                CopyRectTransform(defaultIconTransform, rect);
            }
            icon.Init(item.Id);
            return icon;
        }

        // Selected UIUtils.CopyRectTransform, preserving assignment order.
        private static void CopyRectTransform(RectTransform target, RectTransform source)
        {
            target.pivot = source.pivot;
            target.sizeDelta = source.sizeDelta;
            target.anchorMax = source.anchorMax;
            target.anchorMin = source.anchorMin;
            target.anchoredPosition = source.anchoredPosition;
            target.localScale = source.localScale;
            target.localRotation = source.localRotation;
            target.localPosition = source.localPosition;
        }

        public void RecycleIcon(ItemIcon icon) => icons.Return(icon);
        public IProfessionAssetOperation<Sprite> LoadSprite(string path) => images.LoadAsset<Sprite>("Assets/Image/" + path);
        public void CloseLast() { if (windows.Count > 0) Close(windows[windows.Count - 1].Root); }
        public void ObserveDestroyed(WorldPopupWindow window, Action callback) => window.OnWindowDestory += callback;
        public void StopObservingDestroyed(WorldPopupWindow window, Action callback) => window.OnWindowDestory -= callback;
        public Color LightRed => assets.LightRed;
        public string WrapColor(string text, Color color) => "<color=#" + ColorUtility.ToHtmlStringRGBA(color) + ">" + text + "</color>";

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            while (windows.Count > 0) Destroy(windows[windows.Count - 1]);
            icons.Destory();
            attachments.Dispose();
            poolBinding.Dispose();
            Object.Destroy(poolRoot);
        }
    }
}
