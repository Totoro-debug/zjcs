using System;
using System.Collections.Generic;
using UnityEngine;

namespace Zjcs.Official.EquipmentUI
{
    // EquipInfo/EquipTypeInfo fields consumed by the original suit tooltip.
    public sealed class EquipmentSuitMemberInfo
    {
        public int ClassId, Level, Position, ItemType;
        public IReadOnlyList<int> Professions;
    }

    public interface IEquipmentSuitServices : IEquipmentDetailTextServices
    {
        int Profession { get; }
        bool TryGetSuitEquips(int suitId, out IReadOnlyList<int> itemIds);
        EquipmentSuitMemberInfo EquipInfo(int itemId);
        event Action<Vector2> GlobalPointerDown;
        bool ClickInside(RectTransform rect, Vector2 screenPosition);
    }
}
