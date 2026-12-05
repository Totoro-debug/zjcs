using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.AppearanceDetailUI;
using Zjcs.Official.ItemDetailUI;
using Zjcs.Official.WorldUI;
using Zjcs.Offline.HomeCurrencyUI;

namespace Zjcs.Offline.HomeAppearanceDetails
{
    public sealed class OfflineHomeAppearanceDetailWindow : IDisposable
    {
        readonly OfflineHomeCurrencyWindows windows;
        readonly OfficialAppearanceDetailAssets assets;
        readonly HashSet<GameObject> roots = new HashSet<GameObject>();
        bool disposed;
        public int Count => roots.Count;
        public OfflineHomeAppearanceDetailWindow(OfflineHomeCurrencyWindows windows, OfficialAppearanceDetailAssets assets = null)
        {
            this.windows = windows ?? throw new ArgumentNullException(nameof(windows));
            this.assets = assets ? assets : OfficialAppearanceDetailAssets.LoadDefault();
            windows.WindowClosed += Closed;
        }
        public GameObject Show(int id, long required, IItemDetailBindings details, IAppearanceItemDetailServices services,
            Func<string, string> text, Canvas stackingOwner = null, Action<GameObject> initialized = null)
        {
            if (disposed) throw new ObjectDisposedException(nameof(OfflineHomeAppearanceDetailWindow));
            if (details == null || services == null || text == null) throw new ArgumentNullException();
            var definition = details.Detail(id) ?? throw new ArgumentOutOfRangeException(nameof(id));
            services.GetItemInfo(id);
            return windows.Popup(assets.prefab, text, root => {
                roots.Add(root);
                root.GetComponent<AppearanceItemDetailDialog>().Bind(services);
                root.GetComponentInChildren<ItemDetailDialogSexGo>(true).Bind(services);
                root.GetComponent<ItemDetailDialog>().Bind(details);
                foreach (var button in root.GetComponentsInChildren<OutputAdditionDetailButton>(true)) button.BindNoOutputGroup(definition);
                foreach (var gm in root.GetComponentsInChildren<ItemDetailGmTools>(true)) gm.BindReleaseActor(false, false);
            }, root => {
                if (disposed) { windows.Close(root); return; }
                root.GetComponent<AppearanceItemDetailDialog>().Init(id, required);
                initialized?.Invoke(root);
            }, stackingOwner);
        }
        public GameObject Instantiate(GameObject prefab, Transform parent)
        {
            var root = parent ? parent.GetComponentInParent<WorldPopupWindow>(true) : null;
            if (!root || !roots.Contains(root.gameObject)) throw new InvalidOperationException("Use the live original appearance detail owner.");
            return windows.InstantiateWindowContent(root.gameObject, prefab, parent, false, _ => { });
        }
        void Closed(GameObject root)
        {
            if (!roots.Remove(root)) return;
            if (disposed && roots.Count == 0) windows.WindowClosed -= Closed;
        }
        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            foreach (var root in new List<GameObject>(roots)) windows.Close(root);
            if (roots.Count == 0) windows.WindowClosed -= Closed;
        }
    }
}
