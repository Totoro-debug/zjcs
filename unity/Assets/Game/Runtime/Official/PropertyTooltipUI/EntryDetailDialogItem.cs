// Original property tooltip controllers; explicit scene input, resource and window boundaries.
using System;
using System.Collections.Generic;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.HomePlayerPanelUI;
using Zjcs.Official.PartnersUI;
using Zjcs.Official.SkillsUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Object = UnityEngine.Object;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using Rank = System.Int32;
namespace Zjcs.Official.PropertyTooltipUI {

public class EntryDetailDialogItem : UIBase, IGameObjectPoolItem
{
    public IPropertyTooltipServices Services { get; set; }
	public Image Icon;

	public Image BgImg;

	public GameObject IconGo;

	public MultiLanguageText CountTxt;

	public MultiLanguageText NameTxt;

	public MultiLanguageText DescTxt;

	public GameObject TitleSplitGo;

	public GameObject LineGo;

	[SerializeField]
	private MonoDictionary<EntryDetailAdditionInfoType, AssetGuidProxy<GameObject>> mEntryDetailAdditionGoDic;

	[SerializeField]
	private Transform mAdditionGoContainer;

	private EntryDetailDialog.EntryDetailData mData;

	private bool mIsLast;

	private bool mShowTitleSplit;

	private bool mIsHead;

	[SerializeField]
	private WorldStateSwitcher<bool> mIsHeadSwitcher;

	private Dictionary<EntryDetailAdditionInfoType, GameObject> mAdditionGoInstanceDic = new Dictionary<EntryDetailAdditionInfoType, GameObject>();

	private ProfessionResourceOperationBag mDisposableBag;

	public void Init(EntryDetailDialog.EntryDetailData data, bool isLast, bool showTitleSplit = false, bool isHead = true)
	{
		InitWrapper(() =>
		{
			mData = data;
			mIsLast = isLast;
			mShowTitleSplit = showTitleSplit;
			mIsHead = isHead;
		});
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		mDisposableBag = new ProfessionResourceOperationBag();
		Refresh();
	}

	protected override void OnDisableAndInited()
	{
		mDisposableBag.Dispose();
		UnactivityAdditionGO();
		base.OnDisableAndInited();
	}

	private void Refresh()
	{
		bool flag = !string.IsNullOrEmpty(mData.IconSpritePath);
		bool flag2 = !string.IsNullOrEmpty(mData.BgSpritePath);
		IconGo.gameObject.SetActive(flag);
		((Component)BgImg).gameObject.SetActive(flag2);
		if (flag)
		{
			Icon.sprite = mDisposableBag.Add(Services.Resources.LoadAsset<Sprite>(PropertyTooltipResources.ImagePath(mData.IconSpritePath))).Result;
		}
		if (flag2)
		{
			BgImg.sprite = mDisposableBag.Add(Services.Resources.LoadAsset<Sprite>(PropertyTooltipResources.ImagePath(mData.BgSpritePath))).Result;
		}
		RefreshCount();
		NameTxt.SetKey(mData.NameStr.Key, mData.NameStr.Args);
		DescTxt.SetKey(mData.DescStr.Key, mData.DescStr.Args);
		TitleSplitGo.SetActive(mShowTitleSplit);
		if ((Object)(object)LineGo != (Object)null)
		{
			LineGo.SetActive(!mIsLast);
		}
		mIsHeadSwitcher.SetState(mIsHead);
		RefreshAdditionGO();
	}

	private void RefreshCount()
	{
		if (!((Object)(object)CountTxt == (Object)null))
		{
			bool flag = mData.StackCount > 0;
			((Component)CountTxt).gameObject.SetActive(flag);
			if (flag)
			{
				CountTxt.Format(mData.StackCount.ToString());
			}
		}
	}

	private void RefreshAdditionGO()
	{
		UnactivityAdditionGO();
		if (mData.AdditionInfoDic == null)
		{
			return;
		}
		foreach (KeyValuePair<EntryDetailAdditionInfoType, EntryDetailAdditionBaseInfo> item in mData.AdditionInfoDic)
		{
			GameObject additionGOPrefab = GetAdditionGOPrefab(item.Key);
			additionGOPrefab.SetActive(true);
			additionGOPrefab.GetComponent<EntryDetailAdditionBaseItem>().Init(item.Value);
		}
	}

	private GameObject GetAdditionGOPrefab(EntryDetailAdditionInfoType type)
	{
		if (mAdditionGoInstanceDic.TryGetValue(type, out var value))
		{
			return value;
		}
		if (mEntryDetailAdditionGoDic.TryGetValue(type, out var value2))
		{
			value = Services.Instantiate(mDisposableBag.Add(Services.Resources.LoadAssetByGuid<GameObject>(value2.AssetGuid)).Result, mAdditionGoContainer);
			mAdditionGoInstanceDic[type] = value;
			return value;
		}
		return null;
	}

	private void UnactivityAdditionGO()
	{
		foreach (GameObject value in mAdditionGoInstanceDic.Values)
		{
			value.SetActive(false);
		}
	}

	public void OnGameObjectPoolClear()
	{
	}

	public void OnGameObjectPoolReset()
	{
	}
}

}
