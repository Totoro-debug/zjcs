using System.Collections.Generic;
using UnityEngine;

namespace Zjcs.Official.EquipmentUI
{
    public interface IEquipmentPropertyServices
    {
        int MaxUpgradeLevel { get; }
        EquipmentPropertyValue MainProperty(PlayerEquipPropContext context, int upgradeLevel);
        EquipmentPropertyValue SecondaryProperty(PlayerEquipPropContext context, int upgradeLevel);
        EquipmentPropertyValue OtherProperty(PlayerEquipValueContext context);
        EquipmentSpecialDescription SpecialDescription(PlayerEquipValueContext context,
            SpecialPropSystemType system, PropState state, string format);
        IEquipmentIconItem CreateContextItem(PlayerEquipPropContext context);
        GameObject InstantiateUi(GameObject prefab, Transform parent);
        bool ItemExists(int itemId);
        (int minimum, int maximumExclusive) OtherPropertyCountRange(EquipmentDetailInfo info);
        IReadOnlyList<KeyValuePair<int, int>> SuitAttributes(int suitId);
        EquipmentPropBase SuitProperty(int suitId, int threshold);
        string Text(string key);
        string Format(string key, params object[] arguments);
        void PopupSuit(EquipSuitPropsGroupUI owner, PlayerEquipPropContext context, int suitId,
            IReadOnlyList<int> equippedIds, bool rankMatch, int rank);
    }
}
