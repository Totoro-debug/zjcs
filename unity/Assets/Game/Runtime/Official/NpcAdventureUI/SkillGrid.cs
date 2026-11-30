namespace Zjcs.Official.NpcAdventureUI
{
using ItemIcon = Zjcs.Official.ProfessionUI.ItemIcon;
using PlayerItemDataWrap = Zjcs.Official.ProfessionUI.IProfessionItemData;
using Object = UnityEngine.Object;
using UnityEngine;

public class SkillGrid : SkillGridBase<Transform>
{
	public override void SetIconClick(ItemIcon itemIcon, ItemType itemType)
	{
		if (itemIcon.myItemData == null)
		{
			itemIcon.SetClickListener((ItemIcon _) =>
			{
				mOnClickEmptyIcon?.Invoke(itemType);
			});
		}
		else
		{
			itemIcon.SetClickPopupInfoDialog();
		}
	}
}

}
