using System;
using UnityEngine;
using Object = UnityEngine.Object;
namespace Zjcs.Official.ProfessionUI {
public static class ProfessionItemIconReuse {
    // Original IItemIconManagerExtensions type-aware reuse branch.
    public static ItemIcon TryReuseItemIcon(this IProfessionMaterialServices itemIconManager, ItemIcon itemIcon,
        int classId, Transform slot, Func<int, IProfessionItemInfo> readItem, Func<IProfessionItemInfo, int> itemType)
    {
        var info = readItem(classId);
		if ((Object)(object)itemIcon == (Object)null)
		{
			itemIcon = itemIconManager.GetIcon(info.ClassId, slot);
		}
		else if (itemIcon.myInfo == null || itemType(itemIcon.myInfo) != itemType(info))
		{
			itemIconManager.RecycleIcon(itemIcon);
			itemIcon = itemIconManager.GetIcon(info.ClassId, slot);
		}
		else
		{
			itemIcon.Clear();
			itemIcon.Init(info);
		}
		return itemIcon;
	}
}
}
