// Original window ownership and transition order; explicit local player ports.
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.TreasureUI;
using Zjcs.Official.TreasureCultivation;
using Zjcs.Official.TreasureSlotsUI;
using ElementType=Zjcs.Official.TreasureSlots.ElementType;
namespace Zjcs.Official.TreasurePanelUI
{
using System.Collections.Generic;

using UnityEngine;
using UnityEngine.Events;

public class TreasurePanelTreasureContent : UIBase
{
	[Header("元素选项卡")]
	[SerializeField]
	private WorldTabGroup mElementToggleGroup;

	[Header("元素页面")]
	[SerializeField]
	private TreasureElementTab mElementTab;

	[Header("总览页面")]
	[SerializeField]
	private TreasureSuitTab mSuitTab;

	[Header("碎片页面")]
	[SerializeField]
	private TreasurePieceTab mPieceTab;

	[SerializeField]
	private TreasureSlotsPanelContent mSlotContent;

	[SerializeField]
	private MonoDictionary<TreasureTabCatalog, WorldTabItem> mTabItemDict;

	[SerializeField]
	private MonoDictionary<TreasureTabCatalog, TipDotNodeLinker> mTipDotLinkersDict;

	private TreasureTabCatalog mCurrentCatalog;

	private ITreasureTab mCurrentTable;

	private TreasureTabCatalog? mInitialCatalog;

	private void Awake()
	{
		((UnityEvent<WorldTabItem, bool>)mElementToggleGroup.OnTabItemChanged).AddListener((UnityAction<WorldTabItem, bool>)OnElementToggleGroupValueChanged);
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		WorldTabItem tab = null;
		if (mInitialCatalog.HasValue && mTabItemDict.TryGetValue(mInitialCatalog.Value, out var value))
		{
			tab = value;
		}
		foreach (KeyValuePair<TreasureTabCatalog, TipDotNodeLinker> item in mTipDotLinkersDict)
		{
			ElementType elementType = TreasureElementTabRules.ToElementType(item.Key);
			item.Value.SetNodeInstanceInfo(new Zjcs.Official.HomeTipDots.TreasureElementNodeInstanceInfo((Zjcs.Official.BattleSkillPlayables.ElementType)(int)elementType));
		}
		mElementToggleGroup.ResetTabItem(needNotify: true, tab);
	}

	protected override void OnDisableAndInited()
	{
		mInitialCatalog = null;
		base.OnDisableAndInited();
	}

	protected void OnElementToggleGroupValueChanged(WorldTabItem tabItem, bool isOn)
	{
		if (isOn)
		{
			mCurrentCatalog = ((Component)tabItem).gameObject.GetComponent<TreasureCatalogToggle>().Catalog;
			mSlotContent.Init(TreasureElementTabRules.ToElementType(mCurrentCatalog));
			RefreshElementTabs();
		}
	}

	private void RefreshElementTabs(bool isShow = true)
	{
		ITreasureTab treasureTab = mCurrentCatalog switch
		{
			TreasureTabCatalog.Summary => (ITreasureTab)mSuitTab,
			TreasureTabCatalog.Piece => mPieceTab,
			_ => mElementTab,
		};
		if ((Object)(object)mCurrentTable != (Object)null && (Object)(object)mCurrentTable != (Object)(object)treasureTab)
		{
			mCurrentTable.Hide();
		}
		mCurrentTable = treasureTab;
		if (isShow)
		{
			mCurrentTable.Show(mCurrentCatalog);
		}
	}

	public void Init(TreasureTabCatalog? initialCatalog = null)
	{
		InitWrapper(() =>
		{
			mInitialCatalog = initialCatalog;
		});
	}
}

}
