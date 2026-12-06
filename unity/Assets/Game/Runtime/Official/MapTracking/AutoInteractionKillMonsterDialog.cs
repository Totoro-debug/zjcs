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
using UnityEngine.UI;
public class AutoInteractionKillMonsterDialog : UIBase
{
	[SerializeField]
	private AutoInteractionDialog mAutoInteractionDialog;

	[SerializeField]
	private Image mMonsterIcon;

	[SerializeField]
	private WorldItemProgress mTargetProgess;

	private IAutoKillSupporter mAutoInteractionSupporter;

	private ItemIcon mItemIcon;

	private Action mRefreshCallback;

	private TrackingDisposableBag mDisposableBag;
	public IMapAutoInteractionHandler MapAutoInteractionHandler { get; set; }
	public ITrackingItemIcons ItemIconManager { get; set; }
	public ITrackingResources ResourceLoader { get; set; }

	public IMapAutoInteractionUiServices Services { get; set; }
	private void Awake()
	{
		mRefreshCallback = Refresh;
	}

	public void Init(IAutoKillSupporter autoInteractionTouchSupporter)
	{
		InitWrapper(() =>
		{
			mAutoInteractionSupporter = autoInteractionTouchSupporter;
		});
	}

	public void Init()
	{
		IAutoKillSupporter autoInteractionTouchSupporter = MapAutoInteractionHandler.AutonInteractionSupporter as IAutoKillSupporter;
		Init(autoInteractionTouchSupporter);
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		mDisposableBag = default;
		mAutoInteractionDialog.Init(mAutoInteractionSupporter, mRefreshCallback);
		mMonsterIcon.sprite = TrackingResources.AddSprite(ResourceLoader, mAutoInteractionSupporter.GetIconPath(), ref mDisposableBag).Result;
	}

	protected override void OnDisableAndInited()
	{
		ItemIconManager.RecycleIcon(mItemIcon);
		mDisposableBag.Dispose();
		base.OnDisableAndInited();
	}

	private void Refresh()
	{
		var (leftCount, rightCount) = Services.Player.GetTaskData(mAutoInteractionSupporter.TaskId).GetProgress();
		mTargetProgess.Init(leftCount, rightCount, WorldItemProgress.ProgressType.Require);
	}
}

}
