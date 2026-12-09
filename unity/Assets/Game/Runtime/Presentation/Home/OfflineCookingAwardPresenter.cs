using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Offline.CookingUI;
using Zjcs.Official.HomeAwardUI;

namespace Zjcs.Presentation.Home
{
    // A cooking receipt is already committed. The shared original award window
    // only presents it; neither opening nor closing the window grants items.
    public sealed class OfflineCookingAwardPresenter
    {
        private readonly OfflineHomeAwardPanel windows;
        private readonly IHomeAwardCatalog items;

        public OfflineCookingAwardPresenter(OfflineHomeAwardPanel windows, IHomeAwardCatalog items)
        {
            this.windows = windows ?? throw new ArgumentNullException(nameof(windows));
            this.items = items ?? throw new ArgumentNullException(nameof(items));
        }

        public GameObject Show(OfflineCookingReward receipt, string titleKey)
        {
            if (receipt == null) throw new ArgumentNullException(nameof(receipt));
            return windows.Show(new List<AwardData> {
                new AwardData { Catalog = items, AwardId = receipt.ItemId, Amount = receipt.Amount }
            }, title: titleKey);
        }
    }
}
