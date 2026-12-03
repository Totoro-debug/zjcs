using System;
using System.Globalization;
using System.Linq;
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
                nativeCurrencyWindows.Close, awards.Text, source => BindIncomeItemSource(awards, source)));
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

        private ItemDetailSource BindIncomeItemSource(OfflineHomeBedAwards awards, OfflineHomeIncomeItemDetails.Source row)
        {
            // An unbound source keeps the entire item gated, including sources
            // that happen to be hidden or limited for the current player.
            if (row.BlockCondition != 0) return null;
            var type = (ItemSourceType)row.Type;
            switch (type) {
                case ItemSourceType.FurnitureHangUp:
                    int itemId = int.Parse(row.Parameter, CultureInfo.InvariantCulture);
                    var furniture = host.Rules.Furniture.Single(value => value.classId == itemId);
                    if (furniture.type != (int)Zjcs.Official.HomeUI.EFurniture.Cart) return null;
                    return new ItemDetailSource { Type = type, DescriptionKey = "FurnitureSourceTitle_" + itemId,
                        Limited = !host.HasFurnitureForSkin(furniture.type),
                        BroadcastLimit = () => ShowNativeSystemMessage(awards.IncomeDetails.Localize("ItemInfoDialog.Limit.FurnitureHangUp")),
                        Navigate = (_, __) => { EnsureNativeCartOwner(); nativeCartWindows.ShowCart(); } };
                case ItemSourceType.DelegateTask:
                    // The extracted task-panel owner has not been connected to
                    // the live profile yet. The legacy tab is a placeholder;
                    // neither that tab nor a level limit makes a source bound.
                    return null;
                default: return null;
            }
        }

    }
}
