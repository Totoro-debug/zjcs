// Complete original cooking controller; application owners explicitly supplied.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.Events;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.ItemMergeUI;
using Zjcs.Official.HomeCountControlsUI;
using Zjcs.Official.EquipmentUI;
using ItemInfo = Zjcs.Official.ProfessionUI.IProfessionItemInfo;
using PlayerItemDataWrap = Zjcs.Official.ProfessionUI.IProfessionItemData;
using Player = Zjcs.Official.CookingUI.ICookingViewPlayer;
using CookingInfo = Zjcs.Official.CookingUI.ICookingViewRecipe;
using CookingInfoParser = Zjcs.Official.CookingUI.ICookingViewCatalog;
using ItemType = Zjcs.Official.TreasurePanelData.ItemType;
using ItemComparerType = Zjcs.Official.TreasurePanelData.ItemComparerType;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using Object = UnityEngine.Object;
namespace Zjcs.Official.CookingUI {

public class CookingMakeItemComparer : CookingItemComparer
{
    public CookingMakeItemComparer(ICookingViewServices services) : base(services) { }

	protected override List<(ItemComparerType comparerType, ComparerOrderType orderType)> DefaultComparerPriorityList { get; set; } = new List<(ItemComparerType, ComparerOrderType)>
	{
		(ItemComparerType.Designated, ComparerOrderType.Desc),
		(ItemComparerType.CanMerge, ComparerOrderType.Desc),
		(ItemComparerType.Quality, ComparerOrderType.Desc),
		(ItemComparerType.Type, ComparerOrderType.Desc),
		(ItemComparerType.Score, ComparerOrderType.Desc),
		(ItemComparerType.ClassId, ComparerOrderType.Asc)
	};

	protected override long GetScore(ItemInfo itemInfo, ItemComparerType comparerType)
	{
		if (comparerType == ItemComparerType.CanMerge)
		{
			return GetCookingCanMake(itemInfo);
		}
		return base.GetScore(itemInfo, comparerType);
	}

	private long GetCookingCanMake(ItemInfo itemInfo)
	{
		if (!(Services.GetRecipePart(itemInfo) is CookingInfo cookingInfo))
		{
			return 0L;
		}
		return cookingInfo.CanMake(mPlayer) ? 1 : 0;
	}
}
}
