using System;
using System.Collections.Generic;
using System.Linq;
using Cysharp.Threading.Tasks;
using UnityEngine;
using Zjcs.Offline.HomeCurrencyUI;
using Zjcs.Offline.NativeSpine;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using LanguageType = Zjcs.Official.World.NativeLabelUI.Framework.LanguageType;

namespace Zjcs.Offline.HomeAirshipUI
{
    public sealed class OfflineHomeAirshipIntroductions : IDisposable
    {
        private sealed class Graphics : IWorldLanguageUIRegistry, IWorldLanguageTypeService, IWorldLanguageGraphicResources
        {
            private readonly OfflineProfessionImageResourceLoader images;
            private readonly Dictionary<string, string> aliases;
            private readonly HashSet<WorldMultiLanguageUI> registered = new HashSet<WorldMultiLanguageUI>();
            public LanguageType CurrentLanguage => LanguageType.zh_CN;
            public int OpenHandles { get; private set; }
            public int Registered => registered.Count;
            public Graphics(OfflineHomeAirshipIntroductionAssets.Page page)
            {
                images = new OfflineProfessionImageResourceLoader(page.Images);
                aliases = page.Aliases.ToDictionary(value => value.Path, value => value.Address, StringComparer.Ordinal);
            }
            public void RegisterMultiLanguageUI(WorldMultiLanguageUI component) => registered.Add(component);
            public void UnregisterMultiLanguageUI(WorldMultiLanguageUI component) => registered.Remove(component);
            public IWorldLanguageSpriteHandle LoadSprite(string path)
            {
                if (aliases.TryGetValue(path, out string address)) path = address;
                var operation = images.LoadAsset<Sprite>(path);
                OpenHandles++;
                return new Handle(operation, () => OpenHandles--);
            }
            private sealed class Handle : IWorldLanguageSpriteHandle
            {
                private IProfessionAssetOperation<Sprite> operation;
                private Action release;
                public Handle(IProfessionAssetOperation<Sprite> operation, Action release)
                { this.operation = operation; this.release = release; }
                public Sprite Result => operation != null ? operation.Result : throw new ObjectDisposedException(nameof(Handle));
                public void Release(bool tryUnloadAsset) => Dispose();
                public void Dispose()
                {
                    if (operation == null) return;
                    operation.Dispose(); operation = null;
                    var callback = release; release = null; callback?.Invoke();
                }
            }
        }
        private sealed class Window
        {
            public GameObject Root;
            public NativeSpineAppearanceBindings Appearance;
            public Graphics Graphics;
        }
        private readonly OfflineHomeCurrencyWindows windows;
        private readonly IProfessionAppearanceUIAssetManager manager;
        private readonly Dictionary<int, OfflineHomeAirshipIntroductionAssets.Page> pages;
        private readonly Dictionary<int, Window> active = new Dictionary<int, Window>();
        private readonly List<Window> retired = new List<Window>();
        private bool disposed;
        public IEnumerable<int> ActivityIds => pages.Keys.Where(CanOpen);
        public bool TryGetText(string key, out string value)
        {
            foreach (var page in pages.Values) foreach (var text in page.Texts)
                if (text.Key == key) { value = text.Value; return true; }
            value = null; return false;
        }
        private IEnumerable<Window> Lifetimes => active.Values.Concat(retired);
        public int OpenSpriteHandles => Lifetimes.Sum(value => value.Graphics?.OpenHandles ?? 0);
        public int OpenAppearanceHandles => Lifetimes.Sum(value => value.Appearance?.OpenAssetHandles ?? 0);
        public int OpenTextureHandles => Lifetimes.Sum(value => value.Appearance?.OpenTextureHandles ?? 0);
        public int WindowCount => active.Count;
        public bool Released => disposed && active.Count == 0 && retired.Count == 0;

        public OfflineHomeAirshipIntroductions(OfflineHomeCurrencyWindows windows,
            IProfessionAppearanceUIAssetManager manager, OfflineHomeAirshipIntroductionAssets assets)
        {
            this.windows = windows ?? throw new ArgumentNullException(nameof(windows));
            this.manager = manager ?? throw new ArgumentNullException(nameof(manager));
            if (!assets || string.IsNullOrEmpty(assets.Manifest)) throw new ArgumentException("Use the selected native introduction assets.", nameof(assets));
            pages = assets.Pages.ToDictionary(value => value.ActivityId);
            if (pages.Any(value => !value.Value.Prefab || !value.Value.Images || !value.Value.Appearance))
                throw new InvalidOperationException("A native introduction has unresolved dependencies.");
            windows.WindowClosed += Closed;
        }
        public bool CanOpen(int activityId) => !disposed && pages.ContainsKey(activityId);
        public GameObject Show(int activityId)
        {
            if (disposed) throw new ObjectDisposedException(nameof(OfflineHomeAirshipIntroductions));
            if (!pages.TryGetValue(activityId, out var page)) throw new InvalidOperationException("The native introduction is not installed.");
            if (active.TryGetValue(activityId, out var existing) && existing.Root) return existing.Root;
            var texts = page.Texts.ToDictionary(value => value.Key, value => value.Value, StringComparer.Ordinal);
            var entry = new Window(); active.Add(activityId, entry);
            try
            {
                return windows.Popup(page.Prefab, key => texts.TryGetValue(key, out string text) ? text : key,
                    root => {
                        entry.Root = root;
                        entry.Graphics = new Graphics(page);
                        entry.Appearance = new NativeSpineAppearanceBindings(page.Appearance, manager);
                        foreach (var graphic in root.GetComponentsInChildren<WorldMultiLanguageUI>(true))
                            graphic.Configure(entry.Graphics, entry.Graphics, entry.Graphics);
                        foreach (var appearance in root.GetComponentsInChildren<AppearanceUILite>(true))
                            appearance.Configure(entry.Appearance);
                    }, _ => { });
            }
            catch
            {
                if (active.Remove(activityId))
                {
                    retired.Add(entry);
                    ReleaseAfterRoot(entry).Forget();
                }
                throw;
            }
        }
        private void Closed(GameObject root)
        {
            int[] ids = active.Where(value => ReferenceEquals(value.Value.Root, root)).Select(value => value.Key).ToArray();
            foreach (int id in ids)
            {
                var window = active[id]; active.Remove(id);
                retired.Add(window);
                ReleaseAfterRoot(window).Forget();
            }
            if (disposed && active.Count == 0) windows.WindowClosed -= Closed;
        }
        private async UniTask ReleaseAfterRoot(Window window)
        {
            while (window.Root) await UniTask.NextFrame();
            if ((window.Graphics?.Registered ?? 0) != 0 || (window.Graphics?.OpenHandles ?? 0) != 0)
                throw new InvalidOperationException("Native introduction graphics did not release their owner handles.");
            window.Appearance?.Dispose();
            retired.Remove(window);
        }
        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            foreach (var window in active.Values.ToArray()) if (window.Root) windows.Close(window.Root);
            if (active.Count == 0) windows.WindowClosed -= Closed;
        }
    }
}
