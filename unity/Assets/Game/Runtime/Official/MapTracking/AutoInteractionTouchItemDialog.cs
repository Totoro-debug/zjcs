using Object = UnityEngine.Object;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Official.World.NativeTerrain.Common;
using Zjcs.Official.HomeCountControlsUI;
namespace Zjcs.Official.MapTracking
{
using Object = UnityEngine.Object;
using System;
using UnityEngine;
public class AutoInteractionTouchItemDialog : UIBase
{
	[SerializeField]
	private AutoInteractionDialog mAutoInteractionDialog;

	[SerializeField]
	private RectTransform mIconSlot;

	[SerializeField]
	private WorldItemProgress mTargetProgess;

	[SerializeField]
	private WorldMultiLanguageText mEstimateAwardText;

	private IAutoTouchSupporter mAutoInteractionSupporter;

	private ItemIcon mItemIcon;

	private long mRequireCount;

	private Action mRefreshCallback;
	public IMapAutoInteractionHandler MapAutoInteractionHandler { get; set; }
	public ITrackingItemIcons ItemIconManager { get; set; }

	public IMapAutoInteractionUiServices Services { get; set; }
	private void Awake()
	{
		mRefreshCallback = Refresh;
	}

	public void Init(IAutoTouchSupporter autoInteractionTouchSupporter, long requireCount)
	{
		InitWrapper(() =>
		{
			mAutoInteractionSupporter = autoInteractionTouchSupporter;
			mRequireCount = requireCount;
		});
	}

	public void Init(long requireCount)
	{
		if (!(MapAutoInteractionHandler.AutonInteractionSupporter is IAutoTouchSupporter autoInteractionTouchSupporter))
		{
			string value = ((MapAutoInteractionHandler.AutonInteractionSupporter == null) ? "null" : MapAutoInteractionHandler.AutonInteractionSupporter.GetType().Name);
			UnityEngine.Debug.LogError("Official playable diagnostic");
		}
		else
		{
			Init(autoInteractionTouchSupporter, requireCount);
		}
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		if (mAutoInteractionSupporter == null)
		{
			UnityEngine.Debug.LogError("Official playable diagnostic");
			Services.Close(((Component)this).gameObject);
		}
		else
		{
			mItemIcon = ItemIconManager.GetIcon(mAutoInteractionSupporter.ItemId, (Transform)(object)mIconSlot);
			mAutoInteractionDialog.Init(mAutoInteractionSupporter, mRefreshCallback);
		}
	}

	protected override void OnDisableAndInited()
	{
		if ((Object)(object)mItemIcon != (Object)null)
		{
			ItemIconManager.RecycleIcon(mItemIcon);
			mItemIcon = null;
		}
		base.OnDisableAndInited();
	}

	private void Refresh()
	{
		RefreshTargetProgress();
		RefreshEstimateAward();
	}

	private void RefreshTargetProgress()
	{
		long itemAmount = Services.Player.GetItemAmount(mAutoInteractionSupporter.ItemId);
		if (Math.Max(mRequireCount - itemAmount, 0L) > 0)
		{
			mTargetProgess.Init(itemAmount, mRequireCount, WorldItemProgress.ProgressType.Require);
			return;
		}
		
		mTargetProgess.Init("{0}", new object[] { CultureNumberArg.Compact(itemAmount) }, null);
	}

	private void RefreshEstimateAward()
	{
		long estimateAward = mAutoInteractionSupporter.GetEstimateAward(mAutoInteractionDialog.GetCurrentTouchTimes());
		mEstimateAwardText.SetKey("{0}", CultureNumberArg.Compact(estimateAward));
	}
}

}
