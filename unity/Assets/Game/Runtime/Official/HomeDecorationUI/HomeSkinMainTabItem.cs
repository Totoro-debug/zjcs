// Selected original decoration card; typed player services only.
using System;
using System.Linq;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using ItemInfo = Zjcs.Official.ProfessionUI.IProfessionItemInfo;
using PlayerItemDataWrap = Zjcs.Official.ProfessionUI.IProfessionItemData;
using ItemType = Zjcs.Official.HomeDecorationUI.HomeDecorationItemType;
using FunctionType = Zjcs.Official.HomeHudUI.FunctionType;
namespace Zjcs.Official.HomeDecorationUI
{

public class HomeSkinMainTabItem : MonoBehaviour, IHomeDecorationItemNewMark
{
	public HomeSkinType TabType;

	public ItemType ItemType;

	[SerializeField]
	private string mFunctionTypeStr;

	public WorldStateSwitcher<bool> NewMarkStateSwitcher;

	private bool mInitFunctionType;

	private FunctionType mFunctionType;

	private bool mShowNew;

	public IHomeDecorationSubTabServices Services { private get; set; }

	public FunctionType FunctionType
	{
		get
		{
			if (!mInitFunctionType)
			{
				mFunctionType = Enum.Parse<FunctionType>(mFunctionTypeStr);
			}
			return mFunctionType;
		}
	}

	private void OnEnable()
	{
		Services.Register(this);
	}

	private void OnDisable()
	{
		Services.UnRegister(this);
	}

	public void BeforeNewItemUpdate()
	{
		mShowNew = false;
	}

	public void OnNewItemUpdate(PlayerItemDataWrap itemData)
	{
		if (!mShowNew && ItemType == Services.GetItemType(itemData.Info))
		{
			mShowNew = Services.CanShowNewMark(itemData.Info);
		}
	}

	public void AfterNewItemUpdate()
	{
		NewMarkStateSwitcher.SetState(mShowNew);
	}
}

}
