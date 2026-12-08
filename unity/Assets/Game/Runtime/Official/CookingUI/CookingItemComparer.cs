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

public class CookingItemComparer : ItemMergeViewComparer
{
    protected readonly ICookingViewServices Services;
    protected Player mPlayer => Services.Player;
    public CookingItemComparer(ICookingViewServices services)
        : base(services.GetItemType, services.GetRank, services.PlayerExpItemId) { Services = services; }

	protected override List<(ItemComparerType comparerType, ComparerOrderType orderType)> DefaultComparerPriorityList { get; set; } = new List<(ItemComparerType, ComparerOrderType)>
	{
		(ItemComparerType.Designated, ComparerOrderType.Desc),
		(ItemComparerType.Quality, ComparerOrderType.Desc),
		(ItemComparerType.Type, ComparerOrderType.Desc),
		(ItemComparerType.Score, ComparerOrderType.Desc),
		(ItemComparerType.ClassId, ComparerOrderType.Asc)
	};

	protected override long GetScore(ItemInfo itemInfo, ItemComparerType comparerType)
	{
		return comparerType switch
		{
			ItemComparerType.Designated => Convert.ToInt32(Services.Catalog.GetBestUnlockedRecoveryCookingId(mPlayer) == itemInfo.ClassId),
			ItemComparerType.Type => GetTypeScore(itemInfo),
			ItemComparerType.Score => GetRecoveryScore(itemInfo),
			_ => base.GetScore(itemInfo, comparerType),
		};
	}

	private long GetRecoveryScore(ItemInfo itemInfo)
	{
		if (!(Services.GetRecipePart(itemInfo) is CookingInfo cookingInfo))
		{
			return 0L;
		}
		if (cookingInfo.Type != 0)
		{
			return 0L;
		}
		return Zjcs.Official.Cooking.OfficialCookingQueries.Float2Int(cookingInfo.RecoveryPercent(mPlayer));
	}

	private long GetTypeScore(ItemInfo itemInfo)
	{
		if (!(Services.GetRecipePart(itemInfo) is CookingInfo))
		{
			return 0L;
		}
		return (long)(Services.GetRecipePart(itemInfo) as CookingInfo).Type;
	}
}
}
