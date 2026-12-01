using UnityEngine;
using Zjcs.Offline.Equipment;

namespace Zjcs.Offline.EquipmentUI
{
    public interface IOfflineCharacterEquipmentWindows
    {
        bool HasWindows { get; }
        GameObject CreateEquippedIcon(OfflineEquipmentInstance instance, Transform parent);
        void OpenList(int position);
        void OpenDetail(long instanceId);
        void CloseAll();
        bool HandleEscape();
    }
}
