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
using UnityEngine;
using UnityEngine.UI;

public class MultiLayerPrefabSource : LoopScrollMultiPrefabSource
{
	public Dictionary<int, MultiLayerItemInfo> RefreshInfo;

	public override void ReturnObject(Transform trans, int itemIdx)
	{
		base.ReturnObject(trans, itemIdx);
		MultiLayerItemInfo value;
		if (RefreshInfo == null)
{
Debug.LogWarning("MultiLayerPrefabSource;RefreshInfo == null");
}
		else if (RefreshInfo.TryGetValue(itemIdx, out value))
		{
			value.ReturnFunc?.Invoke(trans, itemIdx);
		}
	}
}

}
