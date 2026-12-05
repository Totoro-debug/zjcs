using System;
using System.Collections.Generic;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Official.AppearanceDetailUI;
using Zjcs.Official.AppearancePreviewUI;
using Zjcs.Official.ItemDetailUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Offline.HomeAppearanceDetails;
using Zjcs.Offline.HomeAppearanceItems;
using Zjcs.Offline.HomeCurrencyUI;

namespace Zjcs.Offline.AppearancePreviewUI
{
    // Shared native factory destination for the selected appearance items.
    // The caller retains its inventory/icon/profile owners through native hide.
    public sealed class OfflineAppearanceItemWindows : IDisposable
    {
        readonly OfflineHomeCurrencyWindows windows;
        readonly OfflineHomeAppearanceItemIcons items;
        readonly IAppearancePreviewServices player;
        readonly OfflineHomeAppearanceDetailWindow details;
        readonly OfflineAppearancePreviewWindow previews;
        readonly IItemDetailBindings definitions;
        readonly Func<string, string> fallback;
        readonly Action<string> message;
        readonly Dictionary<string, string> texts = new Dictionary<string, string>();
        bool disposed, subscribed = true;
        public int Count => details.Count + previews.Count;
        public bool Released => disposed && Count == 0;
        public event Action Changed;

        public OfflineAppearanceItemWindows(OfflineHomeCurrencyWindows windows, OfflineHomeAppearanceItemIcons items,
            IAppearancePreviewServices player, IAppearancePreviewIcons icons, Action<GameObject> bindPreview,
            Func<Func<GameObject, Transform, GameObject>, IItemDetailBindings> createDefinitions,
            Func<string, string> fallback, Action<string> message)
        {
            this.windows = windows ?? throw new ArgumentNullException(nameof(windows));
            this.items = items ?? throw new ArgumentNullException(nameof(items));
            this.player = player ?? throw new ArgumentNullException(nameof(player));
            this.fallback = fallback ?? throw new ArgumentNullException(nameof(fallback));
            this.message = message ?? throw new ArgumentNullException(nameof(message));
            if (createDefinitions == null) throw new ArgumentNullException(nameof(createDefinitions));
            foreach (var asset in new[] { OfficialAppearanceDetailAssets.LoadDefault().texts, OfficialAppearancePreviewAssets.LoadDefault().texts })
                foreach (var row in JObject.Parse(asset.text).Properties()) texts[row.Name] = (string)row.Value;
            details = new OfflineHomeAppearanceDetailWindow(windows);
            try
            {
                definitions = createDefinitions(details.Instantiate) ?? throw new InvalidOperationException("Bind the actual original item definitions.");
                previews = new OfflineAppearancePreviewWindow(windows, player, icons, bindPreview, Text);
            }
            catch { details.Dispose(); throw; }
            windows.WindowClosed += Closed;
        }

        public bool TryOpen(IProfessionItemInfo item, IWindowOperator owner, long required, Action<GameObject> initialized)
        {
            if (disposed) throw new ObjectDisposedException(nameof(OfflineAppearanceItemWindows));
            if (item == null || items.TryGetInfo(item.ClassId) == null) return false;
            GameObject root = null;
            var services = new OfflineHomeAppearanceDetailServices(items, () => player.Player.Sex,
                id => {
                    if (disposed) return;
                    previews.Show(id, stackingOwner: root ? root.GetComponent<Canvas>() : null);
                    Changed?.Invoke();
                }, key => message(Text(key)));
            root = details.Show(item.ClassId, required, definitions, services, Text,
                owner?.Operator ? owner.Operator.GetComponentInParent<Canvas>() : null, initialized);
            Changed?.Invoke();
            return true;
        }
        string Text(string key) => items.TryText(key) ?? (texts.TryGetValue(key, out var value) ? value : fallback(key));
        void Closed(GameObject root)
        {
            Changed?.Invoke();
            ReleaseSubscription();
        }
        void ReleaseSubscription()
        {
            if (!Released || !subscribed) return;
            subscribed = false; windows.WindowClosed -= Closed;
        }
        public void Dispose()
        {
            if (disposed) return; disposed = true;
            details.Dispose(); previews.Dispose(); ReleaseSubscription();
        }
    }
}
