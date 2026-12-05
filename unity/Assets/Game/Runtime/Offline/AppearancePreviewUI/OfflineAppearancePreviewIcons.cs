using System;
using UnityEngine;
using Zjcs.Official.AppearancePreviewUI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.AppearancePreviewUI
{
    public sealed class OfflineAppearancePreviewIcons : IAppearancePreviewIcons
    {
        readonly Func<int, Transform, ItemIcon> get;
        readonly Action<ItemIcon> recycle;
        public OfflineAppearancePreviewIcons(Func<int, Transform, ItemIcon> get, Action<ItemIcon> recycle)
        {
            this.get = get ?? throw new ArgumentNullException(nameof(get));
            this.recycle = recycle ?? throw new ArgumentNullException(nameof(recycle));
        }
        public ItemIcon GetIcon(int id, Transform parent) => get(id, parent);
        public void RecycleIcon(ItemIcon icon) => recycle(icon);
    }
}
