// Migrated from the fixed official source; dependency services are bound by the window host.
namespace Zjcs.Official.ProfessionUI
{
using Object = UnityEngine.Object;
using NoDrawingRayCast = Zjcs.Official.WorldUI.NoDrawingRayCast;
using TabItem = Zjcs.Official.WorldUI.WorldTabItem;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using CultureNumberArg = Zjcs.Official.World.NativeLabelUI.Framework.CultureNumberArg;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Events;

public class TabItemTopBarSwitcher : MonoBehaviour, ITopBarShowTypeProvider
{

	public List<PlayerItemType> ShowTypeList;

	[SerializeField]
	private TopBarHandler mTopBarHandler;

	private TabItem mTab;

	private void Awake()
	{
		mTab = ((Component)this).GetComponent<TabItem>();
		if ((Object)(object)mTab == (Object)null)
		{
			Debug.LogError("物体上未挂载TabItem组件，请检查");
		}
	}

	private void OnEnable()
	{
		if (!((Object)(object)mTab == (Object)null))
		{
			((UnityEvent<bool>)mTab.OnValueChanged).AddListener((UnityAction<bool>)OnTabItemChanged);
			if (mTab.isOn)
			{
				UpdateCurrencyData();
			}
		}
	}

	private void OnDisable()
	{
		if (!((Object)(object)mTab == (Object)null))
		{
			((UnityEvent<bool>)mTab.OnValueChanged).RemoveListener((UnityAction<bool>)OnTabItemChanged);
		}
	}

	private void OnTabItemChanged(bool value)
	{
		if (value)
		{
			UpdateCurrencyData();
		}
	}

	private void UpdateCurrencyData()
	{
		mTopBarHandler.UpdateCurrencyData(ShowTypeList);
	}

	public List<PlayerItemType> GetShowTypes()
	{
		return ShowTypeList;
	}
}

}
