using System;
using System.Collections.Generic;

namespace Zjcs.Official.EquipmentUI
{
    public interface IEquipmentRedDotServices
    {
        IEquipmentIconPlayer Player { get; }
        int Profession { get; }
        event Action<int> OnLevelUpdate;
        event Action<int, int> OnProfessionChange;
        event Action<IEquipmentIconItem, long, object> OnItemCountUpdate;
        bool IsEquipmentType(int itemType);
        int CanEquip(int profession, int itemType, int position);
        IEnumerable<IEquipmentIconItem> FindItemsByPositionTypes(int position);
        long EquipScore(IEquipmentIconItem item);
    }
}
