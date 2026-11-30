using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryNodes;

namespace Zjcs.Official.EquipmentUI
{
    public interface IEquipmentListItem : IProfessionItemData
    {
        ulong ItemIndex { get; }
    }

    // The original player, comparer, icon pool, new-mark manager and window
    // transport. The local host supplies these services before activation.
    public interface IEquipmentListServices
    {
        event Action<int, ulong, ulong> OnEquipUpdate;
        IStoryNodeRegisterMgr StoryNodes { get; }
        void GetCanWearEquipItems(int position, List<IEquipmentListItem> items);
        int CompareOnEquipListPanel(IEquipmentListItem left, IEquipmentListItem right);
        void Close(GameObject window);
        void OpenCompare(IWindowOperator owner, int position, IEquipmentListItem item, Action opened);
        void RegisterNewMark(CharacterPanelEquipListPanelItem item);
        void UnregisterNewMark(CharacterPanelEquipListPanelItem item);
        void RemoveNewItem(ulong index);
        bool IsEquipCabinetTakeOut(ulong index);
        void TriggerNewMarkUpdate(CharacterPanelEquipListPanelItem item);
        ItemIcon ReuseIcon(ItemIcon previous, IEquipmentListItem item, Transform slot);
        void RecycleIcon(ItemIcon icon);
    }
}
