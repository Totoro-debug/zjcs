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

public abstract class BaseMultiLayerItemSet : MonoBehaviour, IGameObjectPoolItem
{
	private RectTransform mRectTransform;

	public MultiLanguageText TypeTitle;

	public GameObject TypeTitleGo;

	public Transform ItemSlot;

	public GameObject ItemPrefab;

	public RectTransform RectTransform
	{
		get
		{
			if ((Object)(object)mRectTransform == (Object)null)
			{
				mRectTransform = ((Component)this).GetComponent<RectTransform>();
			}
			return mRectTransform;
		}
	}

	public void OnGameObjectPoolReset()
	{
	}

	public void OnGameObjectPoolClear()
	{
	}

	public virtual void OnClearItemSlot()
	{
		for (int num = ItemSlot.childCount - 1; num >= 0; num--)
		{
			OnClearItem(ItemSlot.GetChild(num));
		}
	}

	public abstract void OnClearItem(Transform trans);

	public virtual void OnRefreshItemSet(int setCount, int setIndex)
	{
	}

	public abstract GameObject OnRefreshItem(Transform trans, ShowMultiLayerItemInfo info);
}

}
