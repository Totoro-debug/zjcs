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
public class PlayerUIBase : UIBase, IBattleSpeedBound
{
	public IBattleSpeedServices SpeedServices { protected get; set; }
	protected override void Start()
	{
		base.Start();
		if (SpeedServices.MainPlayer != null)
		{
			Instance_OnPlayerUpdate();
		}
		if (SpeedServices.Players != null)
		{
			SpeedServices.Players.OnPlayerUpdate.AddListener(Instance_OnPlayerUpdate);
		}
	}

	protected override void OnDestroy()
	{
		base.OnDestroy();
		if (SpeedServices.Players != null)
		{
			SpeedServices.Players.OnPlayerUpdate.RemoveListener(Instance_OnPlayerUpdate);
		}
	}

	private void Instance_OnPlayerUpdate()
	{
		if (SpeedServices.MainPlayer == null)
		{
			ResetInitState();
		}
		else
		{
			InitWrapper(null);
		}
	}
}

}
