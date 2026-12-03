using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Offline.HomeCurrencyUI;
using Zjcs.Official.ItemDetailUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;

namespace Zjcs.Presentation.Home
{
    // The scene owns inventory/services until every original hide animation ends.
    internal sealed class OfflineNativeItemDetailWindows : IDisposable
    {
        readonly OfflineHomeCurrencyWindows windows;
        readonly HashSet<GameObject> roots = new HashSet<GameObject>();
        bool disposed;
        internal int Count => roots.Count;
        internal event Action Changed;

        internal OfflineNativeItemDetailWindows(OfflineHomeCurrencyWindows windows)
        {
            this.windows = windows ?? throw new ArgumentNullException(nameof(windows));
            windows.WindowClosed += Closed;
        }
        internal bool TryOpen(OfflineNativeItemDetails details, int id, IWindowOperator owner,
            long required, Action<GameObject> initialized)
        {
            if (disposed) throw new ObjectDisposedException(nameof(OfflineNativeItemDetailWindows));
            if (!details.CanOpen(id)) return false;
            var definition = details.Detail(id);
            windows.Popup(details.Assets.Detail, details.Localize, root => {
                roots.Add(root);
                root.GetComponent<ItemDetailDialog>().Bind(details);
                foreach (var button in root.GetComponentsInChildren<OutputAdditionDetailButton>(true))
                    button.BindNoOutputGroup(definition);
                foreach (var gm in root.GetComponentsInChildren<ItemDetailGmTools>(true))
                    gm.BindReleaseActor(false, false);
            }, root => {
                if (disposed) { windows.Close(root); return; }
                root.GetComponent<ItemDetailDialog>().Init(id, required);
                initialized?.Invoke(root);
            }, owner?.Operator ? owner.Operator.GetComponentInParent<Canvas>() : null);
            return true;
        }
        internal GameObject Instantiate(GameObject prefab, Transform parent)
        {
            var owner = parent ? parent.GetComponentInParent<WorldPopupWindow>(true) : null;
            if (!owner || !roots.Contains(owner.gameObject))
                throw new InvalidOperationException("Original item detail content needs its live owning popup.");
            return windows.InstantiateWindowContent(owner.gameObject, prefab, parent, false, _ => { });
        }
        void Closed(GameObject root)
        {
            if (!roots.Remove(root)) return;
            if (disposed && roots.Count == 0) windows.WindowClosed -= Closed;
            Changed?.Invoke();
        }
        internal void CloseAll()
        {
            foreach (var root in new List<GameObject>(roots)) windows.Close(root);
        }
        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            CloseAll();
            if (roots.Count == 0) windows.WindowClosed -= Closed;
        }
    }
}
