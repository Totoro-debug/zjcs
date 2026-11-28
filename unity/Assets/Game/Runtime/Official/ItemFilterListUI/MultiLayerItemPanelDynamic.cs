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
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

public class MultiLayerItemPanelDynamic : MultiLayerItemPanel
{
	protected override int RefreshContentForItemSet(int index, Dictionary<int, MultiLayerItemInfo> funcDict, List<ShowMultiLayerItemInfo> list, LanguageUtils.TextKeyArgWrap subTypeText)
	{
		int itemCount = list.Count;
		MultiLayerItemInfo multiLayerItemInfo = new MultiLayerItemInfo();
		multiLayerItemInfo.ItemPrefabType = MultiLayerItemPrefabType.Set;
		funcDict[index++] = multiLayerItemInfo;
		multiLayerItemInfo.ReturnFunc = (Transform trans, int num) =>
		{
			BaseMultiLayerItemSet component = ((Component)trans).GetComponent<BaseMultiLayerItemSet>();
			ClearItemSlot(component);
		};
		multiLayerItemInfo.ProvideFunc = (Transform trans, int num) =>
		{
			BaseMultiLayerItemSet component = ((Component)trans).gameObject.GetComponent<BaseMultiLayerItemSet>();
			if (subTypeText.IsValid)
			{
				component.TypeTitle.SetKey(subTypeText.Key, subTypeText.Args);
				((Component)component.TypeTitle).gameObject.SetActive(true);
			}
			else
			{
				((Component)component.TypeTitle).gameObject.SetActive(false);
			}
			int childCount = component.ItemSlot.childCount;
			int i = 0;
			
			for (; i < itemCount; i++)
			{
				GameObject val = ((i >= childCount) ? InstantiateItem(component.ItemPrefab, ((Component)component.ItemSlot).transform, false) : ((Component)component.ItemSlot.GetChild(i)).gameObject);
				val.SetActive(true);
				component.OnRefreshItem(val.transform, list[i]);
			}
			for (; i < childCount; i++)
			{
				((Component)component.ItemSlot.GetChild(i)).gameObject.SetActive(false);
			}
			LayoutRebuilder.ForceRebuildLayoutImmediate(component.RectTransform);
		};
		return index;
	}
}

}
