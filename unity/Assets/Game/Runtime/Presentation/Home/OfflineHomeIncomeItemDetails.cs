using System;
using UnityEngine;
using Zjcs.Official.ItemDetailUI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Presentation.Home
{
    internal sealed class OfflineHomeIncomeItemDetails : OfflineNativeItemDetails
    {
        internal OfflineHomeIncomeItemDetails(IProfessionItemIconContext items, IProfessionImageResourceLoader images,
            Func<GameObject, Transform, GameObject> instantiate, Action<GameObject> close, Func<string, string> fallbackText,
            Func<Source, ItemDetailSource> sourceOwner = null)
            : base("Home/income-item-details", items, images, instantiate, close, fallbackText,
                sourceOwner == null ? null : (id, row) => sourceOwner(row)) { }
    }
}
