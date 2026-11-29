// Selected original decoration card; typed player services only.
using System;
using System.Linq;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using ItemInfo = Zjcs.Official.ProfessionUI.IProfessionItemInfo;
using PlayerItemDataWrap = Zjcs.Official.ProfessionUI.IProfessionItemData;
using UnityEngine.Events;
using UnityEngine.UI;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
namespace Zjcs.Official.HomeDecorationUI
{

public abstract class HomeSkinSubTabItem<T> : UIBase, IHomeDecorationItemNewMark where T : Enum
{
	public Toggle ItemToggle;

	public MultiLanguageText NameText;

	public WorldStateSwitcher<bool> NewMarkStateSwitcher;

	private Action<T> mOnSelect;

	private ToggleGroup mToggleGroup;

	protected T mEnumType;

	private bool mShowNewMark;

	public IHomeDecorationSubTabServices Services { protected get; set; }

	public void Init(T themeType, ToggleGroup toggleGroup, bool isSelect, Action<T> onSelect)
	{
		InitWrapper(() =>
		{
			mEnumType = themeType;
			mToggleGroup = toggleGroup;
			mOnSelect = onSelect;
			ItemToggle.isOn = isSelect;
		});
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		ItemToggle.group = mToggleGroup;
		((UnityEvent<bool>)(object)ItemToggle.onValueChanged).AddListener((UnityAction<bool>)OnToggleValueChanged);
		Services.Register(this);
	}

	protected override void OnDisableAndInited()
	{
		((UnityEvent<bool>)(object)ItemToggle.onValueChanged).RemoveListener((UnityAction<bool>)OnToggleValueChanged);
		Services.UnRegister(this);
		mToggleGroup = null;
		mShowNewMark = false;
		base.OnDisableAndInited();
	}

	public void OnToggleValueChanged(bool isOn)
	{
		if (isOn)
		{
			mOnSelect?.Invoke(mEnumType);
		}
	}

	public void BeforeNewItemUpdate()
	{
		mShowNewMark = false;
	}

	public void OnNewItemUpdate(PlayerItemDataWrap itemData)
	{
		if (!mShowNewMark)
		{
			mShowNewMark = OnNewItemUpdate(itemData.Info);
		}
	}

	protected abstract bool OnNewItemUpdate(ItemInfo itemInfo);

	public void AfterNewItemUpdate()
	{
		NewMarkStateSwitcher.SetState(mShowNewMark);
	}
}

}
