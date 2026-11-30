using System;
using UnityEngine;

namespace Zjcs.Official.EquipmentUI
{
    public interface IEquipmentCompareServices
    {
        IEquipmentIconPlayer Player { get; }
        int CurrentFightGameId { get; }
        IEquipmentIconItem Item(ulong index);
        long EquipScore(IEquipmentIconItem item);
        void Wear(int position, ulong index, int gameId, Action succeeded);
        void SystemMessage(string key);
        void Close(GameObject window);
    }
}
