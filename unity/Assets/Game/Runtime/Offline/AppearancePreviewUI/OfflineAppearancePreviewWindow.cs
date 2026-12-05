using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.AppearancePreviewUI;
using Zjcs.Offline.HomeCurrencyUI;

namespace Zjcs.Offline.AppearancePreviewUI
{
    public sealed class OfflineAppearancePreviewWindow : IDisposable
    {
        readonly OfflineHomeCurrencyWindows windows;
        readonly OfficialAppearancePreviewAssets assets;
        readonly IAppearancePreviewServices services;
        readonly IAppearancePreviewIcons icons;
        readonly Action<GameObject> bind;
        readonly Func<string, string> text;
        readonly HashSet<GameObject> roots = new HashSet<GameObject>();
        bool disposed;
        public int Count => roots.Count;
        public OfflineAppearancePreviewWindow(OfflineHomeCurrencyWindows windows, IAppearancePreviewServices services,
            IAppearancePreviewIcons icons, Action<GameObject> bind, Func<string, string> text,
            OfficialAppearancePreviewAssets assets = null)
        {
            this.windows = windows ?? throw new ArgumentNullException(nameof(windows));
            this.services = services ?? throw new ArgumentNullException(nameof(services));
            this.icons = icons ?? throw new ArgumentNullException(nameof(icons));
            this.bind = bind ?? throw new ArgumentNullException(nameof(bind));
            this.text = text ?? throw new ArgumentNullException(nameof(text));
            this.assets = assets ? assets : OfficialAppearancePreviewAssets.LoadDefault();
            windows.WindowClosed += Closed;
        }
        public GameObject Show(int id, PreviewAppearanceDialog.PreviewType type = PreviewAppearanceDialog.PreviewType.Appearance, Canvas stackingOwner = null)
        {
            if (disposed) throw new ObjectDisposedException(nameof(OfflineAppearancePreviewWindow));
            if (services.GetItemInfo(id) == null) throw new ArgumentOutOfRangeException(nameof(id));
            return windows.Popup(assets.prefab, text, root => {
                roots.Add(root); bind(root);
                root.GetComponent<PreviewAppearanceDialog>().Bind(icons);
                root.GetComponentInChildren<PreviewAppearance>(true).Bind(services);
            }, root => {
                if (disposed) { windows.Close(root); return; }
                root.GetComponent<PreviewAppearanceDialog>().Init(id, type);
            }, stackingOwner);
        }
        void Closed(GameObject root)
        {
            if (!roots.Remove(root)) return;
            if (disposed && roots.Count == 0) windows.WindowClosed -= Closed;
        }
        public void Dispose()
        {
            if (disposed) return; disposed = true;
            foreach (var root in new List<GameObject>(roots)) windows.Close(root);
            if (roots.Count == 0) windows.WindowClosed -= Closed;
        }
    }
}
