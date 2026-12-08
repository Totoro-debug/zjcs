// Original furnace host; explicit role services and shared native UI components.
using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.Events;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.ItemMergeUI;
using Zjcs.Official.CookingUI;
using TabItem = Zjcs.Official.WorldUI.WorldTabItem;
using TabGroup = Zjcs.Official.WorldUI.WorldTabGroup;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeFurnaceUI {

public class BagualuPanel : ProfessionPlayerUIBase
{
    private IHomeFurnaceViewServices services;
    private IHomeFurnaceViewServices Services => services ?? throw new InvalidOperationException("Bind the original furnace role before activation.");
    public void Configure(IHomeFurnaceViewServices value) {
        if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind the original furnace while inactive.");
        services = value ?? throw new ArgumentNullException(nameof(value));
    }
    protected override bool PlayerAvailable => Services.PlayerAvailable;
    protected override bool PlayerManagerAvailable => services != null && services.ManagerAvailable;
    protected override SafeAction PlayerUpdateEvent => Services.PlayerUpdated;

	[Serializable]
	public class TabData
	{
		public TabItem TabItem;

		public BagualuFunctionType TabType;
	}

	public List<TabData> TabDatas;

	public TabGroup myToggleGroup;

	public TabItem myGemMergeToggle;

	public WorldStateSwitcher<BagualuFunctionType> StateSwitcher;

	public MergePanel myMergePanel;

	[SerializeField]
	private GameObject mAchievementGemMergerTabItem;

	[SerializeField]
	private CookingPanel mCookingPanel;

	[SerializeField]
	private WorldStateSwitcher<bool> mGemStateSwitcher;

	private BagualuFunctionType? mTargetFunc;

	private Dictionary<BagualuFunctionType, FurnaceFunctionType> mFuncLimitDic = new Dictionary<BagualuFunctionType, FurnaceFunctionType>
	{
		{
			BagualuFunctionType.GemMerge,
			FurnaceFunctionType.GemMerge
		},
		{
			BagualuFunctionType.ItemMerge,
			FurnaceFunctionType.ItemMerge
		},
		{
			BagualuFunctionType.EquipDecompose,
			FurnaceFunctionType.EquipDecompose
		},
		{
			BagualuFunctionType.Cooking,
			FurnaceFunctionType.Cooking
		}
	};

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		((UnityEvent<TabItem, bool>)myToggleGroup.OnTabItemChanged).AddListener((UnityAction<TabItem, bool>)OnToggleValueChanged);
		RefreshTabGroup();
		RefreshToggleSelected();
	}

	protected override void OnDisableAndInited()
	{
		((UnityEvent<TabItem, bool>)myToggleGroup.OnTabItemChanged).RemoveListener((UnityAction<TabItem, bool>)OnToggleValueChanged);
		mTargetFunc = null;
		base.OnDisableAndInited();
	}

	private void RefreshTabGroup()
	{
		foreach (TabData tabData in TabDatas)
		{
			TabItem tabItem = tabData.TabItem;
			if (IsLimitByTabType(tabData.TabType))
			{
				myToggleGroup.UnregisterTab(tabItem);
				((Component)tabItem).gameObject.SetActive(false);
			}
			else
			{
				myToggleGroup.RegisterTab(tabItem);
				((Component)tabItem).gameObject.SetActive(true);
			}
		}
		if (Services.IsFunctionLimited(FurnaceFunctionType.GemMerge))
		{
			mAchievementGemMergerTabItem.gameObject.SetActive(false);
		}
		else
		{
			mAchievementGemMergerTabItem.gameObject.SetActive(true);
		}
	}

	private bool IsLimitByTabType(BagualuFunctionType type)
	{
		if (mFuncLimitDic.TryGetValue(type, out var value))
		{
			return Services.IsPlayerFunctionLimited(value);
		}
		return false;
	}

	private void RefreshGemMergeToggle()
	{
		bool flag = Services.FindGemItems().FirstOrDefault() != null;
		mGemStateSwitcher.SetState(flag);
		if (flag)
		{
			myToggleGroup.RegisterTab(myGemMergeToggle);
		}
		else
		{
			myToggleGroup.UnregisterTab(myGemMergeToggle);
		}
	}

	public void ShowMergeItem(int classId, long requireCount)
	{
		Init(BagualuFunctionType.ItemMerge);
		myMergePanel.ShowDetailPanel(classId, requireCount);
	}

	public void Init(BagualuFunctionType type)
	{
		mTargetFunc = type;
	}

	private void RefreshToggleSelected()
	{
		if (!mTargetFunc.HasValue)
		{
			myToggleGroup.ResetTabItem(needNotify: true);
			return;
		}
		TabDatas.Find((TabData data) => data.TabType == mTargetFunc.Value).TabItem.isOn = true;
	}

	private void OnToggleValueChanged(TabItem item, bool isOn)
	{
		if (isOn)
		{
			BagualuFunctionType tabBagualuFunctionType = GetTabBagualuFunctionType(item);
			StateSwitcher.SetState(tabBagualuFunctionType);
		}
	}

	private BagualuFunctionType GetTabBagualuFunctionType(TabItem item)
	{
		return TabDatas.Find((TabData data) => (Object)(object)data.TabItem == (Object)(object)item)?.TabType ?? BagualuFunctionType.None;
	}

	public Transform GetDefaultRecoveryItem()
	{
		return mCookingPanel.DefaultRecoveryItem;
	}
}

}
