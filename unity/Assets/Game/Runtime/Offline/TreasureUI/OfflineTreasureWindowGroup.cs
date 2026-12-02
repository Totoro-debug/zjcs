using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Offline.HomeCurrencyUI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.TreasureUI
{
    // One scene owns the native detail/piece/cultivation family. Closing the
    // parent after a training request waits for the actual child's Init callback.
    public sealed class OfflineTreasureWindowGroup : IDisposable
    {
        sealed class Entry
        {
            public MonoBehaviour View;
            public Action Close;
            public Action Unsubscribe;
        }
        readonly MonoBehaviour host;
        readonly OfflineHomeCurrencyWindows windows;
        readonly Func<OfflineTreasureDetailWindowView, OfflineTreasureDetailWindowContext> detail;
        readonly Func<OfflineTreasurePromoteWindowView, OfflineTreasurePromoteWindowContext> promote;
        readonly List<Entry> entries = new List<Entry>();
        bool disposed;
        public int Count => entries.Count;
        public event Action Changed;

        public OfflineTreasureWindowGroup(MonoBehaviour host, OfflineHomeCurrencyWindows windows,
            Func<OfflineTreasureDetailWindowView, OfflineTreasureDetailWindowContext> detail,
            Func<OfflineTreasurePromoteWindowView, OfflineTreasurePromoteWindowContext> promote)
        {
            this.host = host ? host : throw new ArgumentNullException(nameof(host));
            this.windows = windows ?? throw new ArgumentNullException(nameof(windows));
            this.detail = detail ?? throw new ArgumentNullException(nameof(detail));
            this.promote = promote ?? throw new ArgumentNullException(nameof(promote));
        }
        public OfflineTreasureDetailWindowView OpenDetail(int id, bool operations = false,
            bool replace = false, Action<GameObject> initialized = null)
            => OpenDetailView((view, context) => view.Open(context, id, operations, replace), initialized);
        public OfflineTreasureDetailWindowView OpenDetail(Zjcs.Official.TreasureProperties.SnapshotTreasure snapshot,
            bool operations = false, Action<GameObject> initialized = null)
        {
            if (snapshot == null) throw new ArgumentNullException(nameof(snapshot));
            return OpenDetailView((view, context) => view.Open(context, snapshot, operations), initialized);
        }
        public OfflineTreasureDetailWindowView OpenPiece(int id, bool buttons = false, long required = 0,
            Action<GameObject> initialized = null)
            => OpenDetailView((view, context) => view.OpenPiece(context, id, buttons, required), initialized);
        public OfflineTreasureDetailWindowView OpenPiece(IProfessionItemData item, bool buttons = false,
            long required = 0, Action<GameObject> initialized = null)
        {
            if (item == null) throw new ArgumentNullException(nameof(item));
            return OpenDetailView((view, context) => view.OpenPiece(context, item, buttons, required), initialized);
        }
        OfflineTreasureDetailWindowView OpenDetailView(
            Action<OfflineTreasureDetailWindowView, OfflineTreasureDetailWindowContext> open,
            Action<GameObject> initialized)
        {
            EnsureOpen();
            var view = host.gameObject.AddComponent<OfflineTreasureDetailWindowView>();
            var entry = new Entry { View = view, Close = view.Close };
            Action released = () => Remove(entry);
            view.Released += released;
            entry.Unsubscribe = () => view.Released -= released;
            entries.Add(entry);
            try
            {
                var context = detail(view) ?? throw new InvalidOperationException("Bind the scene's actual detail owners.");
                if (!ReferenceEquals(context.Windows, windows))
                    throw new InvalidOperationException("Native treasure children must use the scene popup host.");
                var previous = context.Initialized;
                context.Initialized = root => Ready(entry, root, () => { previous?.Invoke(root); initialized?.Invoke(root); });
                open(view, context);
                return view;
            }
            catch { Remove(entry); throw; }
        }
        public OfflineTreasurePromoteWindowView OpenPromote(IProfessionItemData item, Action initialized = null)
        {
            if (item == null) throw new ArgumentNullException(nameof(item));
            EnsureOpen();
            var view = host.gameObject.AddComponent<OfflineTreasurePromoteWindowView>();
            var entry = new Entry { View = view, Close = view.Close };
            Action released = () => Remove(entry);
            view.Released += released;
            entry.Unsubscribe = () => view.Released -= released;
            entries.Add(entry);
            try
            {
                var context = promote(view) ?? throw new InvalidOperationException("Bind the scene's actual cultivation owners.");
                if (!ReferenceEquals(context.Windows, windows))
                    throw new InvalidOperationException("Native treasure children must use the scene popup host.");
                var previous = context.Initialized;
                context.Initialized = root => Ready(entry, root, () => { previous?.Invoke(root); initialized?.Invoke(); });
                view.Open(context, item.Id);
                return view;
            }
            catch { Remove(entry); throw; }
        }
        void Ready(Entry entry, GameObject root, Action initialized)
        {
            if (disposed || !entries.Contains(entry)) { windows.Close(root); return; }
            initialized();
        }
        void Remove(Entry entry)
        {
            if (!entries.Remove(entry)) return;
            entry.Unsubscribe();
            if (entry.View) UnityEngine.Object.Destroy(entry.View);
            Changed?.Invoke();
        }
        public void CloseAll()
        {
            foreach (var entry in entries.ToArray()) {
                entry.Close();
            }
        }
        void EnsureOpen()
        {
            if (disposed || !host) throw new ObjectDisposedException(nameof(OfflineTreasureWindowGroup));
        }
        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            CloseAll();
        }
    }
}
