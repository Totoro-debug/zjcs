// Migrated official Map13 world-label call path; see source receipt.
namespace Zjcs.Official.World.NativeMap13Labels
{
using Object = UnityEngine.Object;
using Zjcs.Official.World.NativeLabelUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using UnityEngine;

public class MapRegionStrengthDisplayUI : UIBase
{
	[Header("为True的时候是被境界压制")]
	[SerializeField]
	private StateSwitcher<bool> mRankSuppressionSwitcher;

	[Header("不同StrengthDisplayType显示的内容")]
	[SerializeField]
	private StateSwitcher<MapRegionStrengthDisplayType> mRegionStrengthDisplaySwitcher;

	[Header("区域描述表现切换工具")]
	[SerializeField]
	private MapRegionDescHelper mRegionDescHelper;

	[Header("变色组件")]
	[SerializeField]
	private UIColorByLevel mUIColorByLevel;

	private MapRegionInfo mRegionCfg;
	private readonly RegionStrengthDisplay<MapRegionStrengthDisplayType> display =
		new RegionStrengthDisplay<MapRegionStrengthDisplayType>();

	public void Init(MapRegionInfo regionInfo) => InitWrapper(() => mRegionCfg = regionInfo);

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		display.Enable(BindDescription,
			() => Services.Data.CalcRankSuppression(Services.Player.SubRank, mRegionCfg.SubRank),
			mRankSuppressionSwitcher, () => mRegionCfg.StrengthDisplayType, mRegionStrengthDisplaySwitcher,
			() => Services.Player.CombatRating,
			handler => { if (Services.Player != null) Services.Player.OnCombatRatingChanged += handler; },
			handler => { if (Services.Player != null) Services.Player.OnCombatRatingChanged -= handler; },
			() => mRegionCfg.CombatRatingLevelValues, level => mUIColorByLevel.SetColorByLevel(level));
	}

	private void BindDescription()
	{
		mRegionDescHelper.Services = Services;
		mRegionDescHelper.Init(mRegionCfg);
	}

	protected override void OnDestroy()
	{
		display.ReleasePlayer();
		mRegionCfg = null;
		base.OnDestroy();
	}

	protected override void OnDisableAndInited()
	{
		display.Disable(mRegionDescHelper.Release);
		base.OnDisableAndInited();
	}
}

}
