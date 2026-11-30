using UnityEngine;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.NpcAdventureUI
{
    public interface IItemIconManager
    {
        ItemIcon GetIcon(IProfessionItemData data, Transform parent);
        void RecycleIcon(ItemIcon icon);
    }
}
