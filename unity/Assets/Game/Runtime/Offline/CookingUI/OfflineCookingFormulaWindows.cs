using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Offline.HomeCurrencyUI;
using Zjcs.Official.CookingDetailUI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.CookingUI
{
    // The role retains its shared services until Released. Each native detail
    // keeps its own inactive binding scope through the complete hide animation.
    public sealed class OfflineCookingFormulaWindows : IDisposable
    {
        private readonly OfflineHomeCurrencyWindows windows;
        private readonly OfflineCookingDetailAssets assets;
        private readonly Func<int, OfflineCookingDetailViewContext> bindings;
        private readonly Func<int, IProfessionItemData> itemData;
        private readonly Func<string, string> localize;
        private readonly Canvas stackingOwner;
        private readonly Dictionary<GameObject, OfflineCookingDetailView> views = new Dictionary<GameObject, OfflineCookingDetailView>();
        private bool closing;
        public bool IsReleased { get; private set; }
        public event Action Released;

        public OfflineCookingFormulaWindows(OfflineHomeCurrencyWindows windows, OfflineCookingDetailAssets assets,
            Func<int, OfflineCookingDetailViewContext> bindings, Func<int, IProfessionItemData> itemData,
            Func<string, string> localize, Canvas stackingOwner = null)
        {
            this.windows = windows ?? throw new ArgumentNullException(nameof(windows));
            this.assets = assets ? assets : throw new ArgumentNullException(nameof(assets));
            this.bindings = bindings ?? throw new ArgumentNullException(nameof(bindings));
            this.itemData = itemData ?? throw new ArgumentNullException(nameof(itemData));
            this.localize = localize ?? throw new ArgumentNullException(nameof(localize));
            this.stackingOwner = stackingOwner;
            windows.WindowClosed += OnClosed;
        }

        public void Popup(IProfessionItemInfo info, IWindowOperator owner, long required, Action<GameObject> initialized)
        {
            if (info == null) throw new ArgumentNullException(nameof(info));
            Show(info.ClassId, required, initialized);
        }

        public GameObject Show(int id, long required = 0, Action<GameObject> initialized = null)
        {
            if (closing) throw new ObjectDisposedException(nameof(OfflineCookingFormulaWindows));
            return windows.Popup(assets.Formula, localize, root => {
                var view = new OfflineCookingDetailView();
                views.Add(root, view);
                view.Bind(root, bindings(id));
            }, root => {
                var dialog = root.GetComponent<CookingFormulaUseDetailDialog>();
                var data = itemData(id);
                if (data != null) dialog.Init(data, required);
                else dialog.Init(id, required);
                initialized?.Invoke(root);
            }, stackingOwner);
        }

        public void ShowUse(GameObject root, bool show)
        {
            if (!root || !views.ContainsKey(root)) throw new ArgumentException("Use the owning original formula window.", nameof(root));
            root.GetComponent<CookingFormulaUseDetailDialog>().UseItemContent.ShowUseBtn(show);
        }

        private void OnClosed(GameObject root)
        {
            if (views.TryGetValue(root, out var view)) {
                views.Remove(root); view.Dispose();
            }
            TryRelease();
        }

        public void Dispose()
        {
            if (closing) return;
            closing = true;
            foreach (var root in new List<GameObject>(views.Keys)) windows.Close(root);
            TryRelease();
        }

        private void TryRelease()
        {
            if (!closing || views.Count != 0 || IsReleased) return;
            windows.WindowClosed -= OnClosed;
            IsReleased = true;
            Released?.Invoke();
        }
    }
}
