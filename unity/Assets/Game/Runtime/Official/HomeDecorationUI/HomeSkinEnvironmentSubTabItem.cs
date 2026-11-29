// Selected original decoration card; typed player services only.
using System;
using System.Linq;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using ItemInfo = Zjcs.Official.ProfessionUI.IProfessionItemInfo;
using PlayerItemDataWrap = Zjcs.Official.ProfessionUI.IProfessionItemData;
using Zjcs.Official.HomeUI;
using Zjcs.Official.HomeEntityCreation;
using ItemType = Zjcs.Official.HomeDecorationUI.HomeDecorationItemType;
namespace Zjcs.Official.HomeDecorationUI
{

public class HomeSkinEnvironmentSubTabItem : HomeSkinSubTabItem<HomeEnvironmentType>
{
	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		NameText.SetKey(HomeDecorationLanguage.GetHomeEnvironmentNameKey(mEnumType));
	}

	protected override bool OnNewItemUpdate(ItemInfo itemInfo)
	{
		if (Services.GetItemType(itemInfo) != ItemType.HomeEnvironmentSkin)
		{
			return false;
		}
		if (Services.GetEnvironmentType(itemInfo.ClassId) == mEnumType)
		{
			return Services.CanShowNewMark(itemInfo);
		}
		return false;
	}
}

}
