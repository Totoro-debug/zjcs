using System;
using UnityEngine;
using Zjcs.Official.ItemDetailUI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeHudView
    {
        internal bool TryShowIncomeItemDetail(OfflineHomeBedAwards awards, IProfessionItemInfo item,
            IWindowOperator owner, long required, Action<GameObject> callback)
        {
            if (nativeCurrencyWindows == null) return false;
            var details = awards.IncomeDetails ?? (awards.IncomeDetails = new OfflineHomeIncomeItemDetails(
                awards, awards.Images, (prefab, parent) => awards.Instantiate(prefab, parent, EUIInstantiateFlag.None),
                nativeCurrencyWindows.Close, awards.Text));
            if (!details.CanOpen(item.ClassId)) return false;
            nativeCurrencyWindows.Popup(details.Assets.Detail, details.Localize,
                root => {
                    root.GetComponent<ItemDetailDialog>().Bind(details);
                    var definition = details.Detail(item.ClassId);
                    foreach (var button in root.GetComponentsInChildren<OutputAdditionDetailButton>(true))
                        button.BindNoOutputGroup(definition);
                    foreach (var gm in root.GetComponentsInChildren<ItemDetailGmTools>(true))
                        gm.BindReleaseActor(false, false);
                },
                root => { root.GetComponent<ItemDetailDialog>().Init(item.ClassId, required); callback?.Invoke(root); });
            return true;
        }
    }
}
