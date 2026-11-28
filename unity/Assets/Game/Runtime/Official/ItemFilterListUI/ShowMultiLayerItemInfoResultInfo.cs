// Original layered item-list controller; shared controls and explicit owner services.
namespace Zjcs.Official.ItemFilterListUI
{
using System;
using Object=UnityEngine.Object;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.PartnersUI;
using MultiLanguageText=Zjcs.Official.WorldUI.WorldMultiLanguageText;
using ItemInfo=Zjcs.Official.ProfessionUI.IProfessionItemInfo;
using PlayerItemDataWrap=Zjcs.Official.ProfessionUI.IProfessionItemData;
using LanguageUtils=Zjcs.Official.ItemFilterListUI.ItemFilterListLanguage;
using System.Collections.Generic;

public class ShowMultiLayerItemInfoResultInfo
{
	public List<ShowMultiLayerItemInfo> ResultsForNoneLayer;

	public List<ShowMultiLayerItemInfoForOneLayer> ResultsForOneLayer;

	public List<ShowMultiLayerItemInfoForTwoLayer> ResultsForTowLayer;

	public ShowMultiLayerContentMode Mode;

	public (Dictionary<int, MultiLayerItemInfo> dict, int count) RefreshInfo;

	public static ShowMultiLayerItemInfoResultInfo CreateTowLayerMode(List<ShowMultiLayerItemInfoForTwoLayer> results)
	{
		return new ShowMultiLayerItemInfoResultInfo
		{
			ResultsForTowLayer = results,
			Mode = ShowMultiLayerContentMode.TwoLayer
		};
	}

	public static ShowMultiLayerItemInfoResultInfo CreateOneLayerMode(List<ShowMultiLayerItemInfoForOneLayer> results)
	{
		return new ShowMultiLayerItemInfoResultInfo
		{
			ResultsForOneLayer = results,
			Mode = ShowMultiLayerContentMode.OneLayer
		};
	}

	public static ShowMultiLayerItemInfoResultInfo CreateNoneLayerMode(List<ShowMultiLayerItemInfo> results)
	{
		return new ShowMultiLayerItemInfoResultInfo
		{
			ResultsForNoneLayer = results,
			Mode = ShowMultiLayerContentMode.NoneLayer
		};
	}
}

}
