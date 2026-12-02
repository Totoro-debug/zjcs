using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.HomeTaskUI
{
    // Achievement panels borrow the city's original item icons from the same
    // pools as task rewards. The narrow port preserves the native count/click UI.
    public sealed class OfflineHomeAchievementRewardIcons
    {
        sealed class Icon : IProfessionRewardIcon
        {
            public OfflineHomeTaskRewardIcon Native;
            public void SetCount(long count) => Native.Native.SetCount(count);
            public void SetClickPopupInfoDialog() => Native.SetClickPopupInfoDialog();
        }
        readonly OfflineHomeTaskRewardIcons pool;
        readonly HashSet<Icon> borrowed = new HashSet<Icon>();
        public int Count => borrowed.Count;
        public OfflineHomeAchievementRewardIcons(OfflineHomeTaskRewardIcons pool)
            => this.pool = pool ?? throw new ArgumentNullException(nameof(pool));
        public IProfessionRewardIcon GetIcon(int itemId, Transform parent)
        {
            var icon = new Icon { Native = (OfflineHomeTaskRewardIcon)pool.GetIcon(itemId, parent) };
            borrowed.Add(icon);
            return icon;
        }
        public void RecycleIcon(IProfessionRewardIcon value)
        {
            if (!(value is Icon icon) || !borrowed.Remove(icon))
                throw new ArgumentException("Return an active reward icon borrowed from this owner.", nameof(value));
            pool.RecycleIcon(icon.Native);
            icon.Native = null;
        }
    }
}
