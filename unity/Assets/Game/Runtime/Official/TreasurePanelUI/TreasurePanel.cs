// Original window ownership and transition order; explicit local player ports.
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.TreasureUI;
using Zjcs.Official.TreasureCultivation;
using Zjcs.Official.TreasureSlotsUI;
using ElementType=Zjcs.Official.TreasureSlots.ElementType;
namespace Zjcs.Official.TreasurePanelUI
{
using System;


using UnityEngine;
using UnityEngine.Events;
using UnityEngine.Serialization;
using UnityEngine.UI;

public class TreasurePanel : UIBase, ITreasureWindowActor
{
    private ITreasureWindowServices services;
    private ITreasureWindowServices Services=>services??throw new InvalidOperationException("Bind the original treasure window before activation.");
    public void ConfigureWindow(ITreasureWindowServices value)=>services=value??throw new ArgumentNullException(nameof(value));

	private enum ReplaceType
	{
		None,
		Top,
		Bottom
	}

	[SerializeField]
	private Button mCancelReplaceBtn;

	[SerializeField]
	private WorldStateSwitcher<ReplaceType> mReplaceStates;

	[Header("选项卡")]
	[SerializeField]
	private WorldTabGroup mToggleGroup;

	[SerializeField]
	private MonoDictionary<TreasureTabType, WorldTabItem> mTabDict;

	[SerializeField]
	private TreasurePanelTreasureContent mTreasurePanelTreasureContent;

	[FormerlySerializedAs("StateSwitcher")]
	[SerializeField]
	private WorldStateSwitcher<TreasureTabType> mStateSwitcher;

	private TreasureTabType? mInitialTab;

	private TreasureTabCatalog? mInitialCatalog;

	private ITreasureReplaceEventLisener ReplaceListener=>Services.Icons.ReplaceListener;

	private void Awake()
	{
		((UnityEvent<WorldTabItem, bool>)mToggleGroup.OnTabItemChanged).AddListener((UnityAction<WorldTabItem, bool>)OnToggleGroupValueChanged);
	}

	protected override void OnEnableAndInited()
	{


		base.OnEnableAndInited();
		WorldTabItem tab = null;
		if (mInitialTab.HasValue && mTabDict.TryGetValue(mInitialTab.Value, out var value))
		{
			tab = value;
		}
		Services.OnSetupTreasureSlot += OnCancelReplace;
		mToggleGroup.ResetTabItem(needNotify: true, tab);
		ITreasureReplaceEventLisener replaceListener = ReplaceListener;
		replaceListener.OnTreasureStartReplace = (Action<TreasureReplaceInfo>)Delegate.Combine(replaceListener.OnTreasureStartReplace, new Action<TreasureReplaceInfo>(OnTreasureReplace));
		ITreasureReplaceEventLisener replaceListener2 = ReplaceListener;
		replaceListener2.OnTreasureCancelReplace = (Action)Delegate.Combine(replaceListener2.OnTreasureCancelReplace, new Action(OnReplaceCanceled));
		((UnityEvent)mCancelReplaceBtn.onClick).AddListener((UnityAction)OnCancelReplace);
		mReplaceStates.SetState(ReplaceType.None);
	}

	protected override void OnDisableAndInited()
	{


		mInitialTab = null;
		mInitialCatalog = null;
		ITreasureReplaceEventLisener replaceListener = ReplaceListener;
		replaceListener.OnTreasureStartReplace = (Action<TreasureReplaceInfo>)Delegate.Remove(replaceListener.OnTreasureStartReplace, new Action<TreasureReplaceInfo>(OnTreasureReplace));
		ITreasureReplaceEventLisener replaceListener2 = ReplaceListener;
		replaceListener2.OnTreasureCancelReplace = (Action)Delegate.Remove(replaceListener2.OnTreasureCancelReplace, new Action(OnReplaceCanceled));
		((UnityEvent)mCancelReplaceBtn.onClick).RemoveListener((UnityAction)OnCancelReplace);
		if (Services.Icons.PlayerAvailable)
		{
			Services.OnSetupTreasureSlot -= OnCancelReplace;
		}
		OnCancelReplace();
		base.OnDisableAndInited();
	}

	private void OnTreasureReplace(TreasureReplaceInfo info)
	{
		bool flag = Services.IsTreasureInSlot(info.TreasureClassId);
		mReplaceStates.SetState((!flag) ? ReplaceType.Top : ReplaceType.Bottom);
	}

	private void OnCancelReplace()
	{
		ReplaceListener.FireOnTreasureCancelReplace();
		mReplaceStates.SetState(ReplaceType.None);
	}

	private void OnReplaceCanceled()
	{
		mReplaceStates.SetState(ReplaceType.None);
	}

	protected void OnToggleGroupValueChanged(WorldTabItem tabItem, bool isOn)
	{
		if (isOn)
		{
			TreasureTabType type = ((Component)tabItem).GetComponent<TreasureTabToggle>().Type;
			if (type == TreasureTabType.Treasure)
			{
				mTreasurePanelTreasureContent.Init(mInitialCatalog);
			}
			mStateSwitcher.SetState(type);
		}
	}

	public void Init(TreasureTabType? initialTab = null, TreasureTabCatalog? initialCatalog = null)
	{
		InitWrapper(() =>
		{
			mInitialTab = initialTab;
			mInitialCatalog = initialCatalog;
		});
	}
}

}
