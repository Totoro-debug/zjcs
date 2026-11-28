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

public interface IShowMultiLayerSourceOperation
{
	List<ShowMultiLayerItemInfo> GetSources();

	List<ShowMultiLayerItemInfo> SortResult(List<ShowMultiLayerItemInfo> sources);

	List<ShowMultiLayerItemInfo> SelectResult(List<ShowMultiLayerItemInfo> sources, Dictionary<CommonFilterType, HashSet<object>> filterInfos);

	ShowMultiLayerItemInfoResultInfo OnRefreshContent(List<ShowMultiLayerItemInfo> sources);

	void OnResetFilterSort();
}

}
