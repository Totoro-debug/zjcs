namespace Zjcs.Official.BattleSpeedUI
{
using Object=UnityEngine.Object;
using GameUIBase=Zjcs.Official.BattleHudUI.GameUIBase;
using FightPanelModuleBase=Zjcs.Official.BattleHudUI.FightPanelModuleBase;
using IFightMainPanelCommonContext=Zjcs.Official.BattleHudUI.IFightMainPanelCommonContext;
using FightMainPanelExtBehaviour=Zjcs.Official.BattleHudUI.FightMainPanelExtBehaviour;
using EVisibilityOwner=Zjcs.Official.BattleHudUI.EVisibilityOwner;
using ISyncRotateAnimationProvider=Zjcs.Official.BattleHudUI.ISyncRotateAnimationProvider;
using MyFight=Zjcs.Official.BattleHudUI.BattleHudFight;
using UIBase=Zjcs.Official.ProfessionUI.UIBase;
using MultiLanguageText=Zjcs.Official.WorldUI.WorldMultiLanguageText;
using CountRedDotImage=Zjcs.Official.WorldUI.WorldCountRedDotImage;
using IStateConfig=Zjcs.Official.World.NativeLabelUI.IStateConfig;
using StateConfigValue=Zjcs.Official.World.NativeLabelUI.StateConfigValue;
using UnityEngine;

public class FightMainPanelSpeedModule : FightPanelModuleBase, IBattleSpeedBound
{
	public IBattleSpeedServices SpeedServices { protected get; set; }
	private FightMainPanelSpeedUI mSpeedUI;

	private bool mIsSyncProviderAdded;

	public override EVisibilityOwner VisibilityOwner => EVisibilityOwner.Self;

	public override void Init(IFightMainPanelCommonContext panel)
	{
		base.Init(panel);
		mSpeedUI = ((Component)this).GetComponent<FightMainPanelSpeedUI>();
	}

	public override void OnActivate()
	{
		if (!IsShowSpeedUI())
		{
			SetModuleVisible(visible: false);
			return;
		}
		SetModuleVisible(visible: true);
		if ((Object)(object)mSpeedUI != (Object)null && !mIsSyncProviderAdded)
		{
			Panel.AddSyncRotateAnimationProvider(mSpeedUI);
			mIsSyncProviderAdded = true;
		}
	}

	public override void OnDispose()
	{
		if (mIsSyncProviderAdded && (Object)(object)mSpeedUI != (Object)null && Panel != null)
		{
			Panel.RemoveSyncRotateAnimationProvider(mSpeedUI);
		}
		mIsSyncProviderAdded = false;
		base.OnDispose();
	}

	private bool IsShowSpeedUI()
	{
		FightMainPanelExtBehaviour extBehaviour = Panel.ExtBehaviour;
		if ((Object)(object)extBehaviour != (Object)null && extBehaviour.IsShowSpeedUI(out var isShow))
		{
			return isShow;
		}
		if (SpeedServices.FightRoot.StageInfo.Type == StageType.RecordFight)
		{
			return false;
		}
		if (SpeedServices.MainPlayer.GameState == PlayerFightState.JustWatching)
		{
			return false;
		}
		return true;
	}
}

}
