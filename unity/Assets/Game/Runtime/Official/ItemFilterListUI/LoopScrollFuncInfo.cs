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
using UnityEngine;

public class LoopScrollFuncInfo
{
	public Func<int, GameObject> GetObjFunc;

	public Action<Transform, int> ProvideFunc;

	public Action<Transform, int> ReturnFunc;
}

}
