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
using UnityEngine;

public class ItemListTypeMultiText : MonoBehaviour
{
	public MultiLanguageText TypeText;

	public void SetKey(string textKey)
	{
		TypeText.SetKey(textKey);
	}

	public void Format(params object[] args)
	{
		TypeText.Format(args);
	}

	public void FormatKey(string textKey, params object[] args)
	{
		TypeText.SetKey(textKey, args);
	}
}

}
