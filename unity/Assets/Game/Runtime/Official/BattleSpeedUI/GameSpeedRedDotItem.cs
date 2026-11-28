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

public class GameSpeedRedDotItem : RedDotItemBase
{

	public IBattleSpeedFightRoot mFightRoot { protected get; set; }

	protected override void OnEnableAndInited()
	{
		if (!SpeedServices.MainPlayer.IsBattleAccelerateLimited())
		{
			BattleSpeedBlackboardKey dataKey = new BattleSpeedBlackboardKey(BattleSpeedBlackboardValue.GameSpeedClicked);
			SpeedServices.MainPlayer.GetBlackboardDataValue<bool>(dataKey);
			SpeedServices.MainPlayer.OnUpdateBlackboardData += MainPlayer_OnUpdateBlackboardData;
			base.OnEnableAndInited();
		}
	}

	protected override void OnDisableAndInited()
	{
		if (SpeedServices.MainPlayer != null)
		{
			SpeedServices.MainPlayer.OnUpdateBlackboardData -= MainPlayer_OnUpdateBlackboardData;
		}
		base.OnDisableAndInited();
	}

	public void MainPlayer_OnUpdateBlackboardData(IBattleSpeedBlackboardKey key, object data)
	{
		if (key.IsPlayerData)
		{
			Refresh();
		}
	}

	public override bool ShowRedDot()
	{
		BattleSpeedBlackboardKey dataKey = new BattleSpeedBlackboardKey(BattleSpeedBlackboardValue.GameSpeedClicked);
		bool blackboardDataValue = SpeedServices.MainPlayer.GetBlackboardDataValue<bool>(dataKey);
		BattleSpeedBlackboardKey dataKey2 = new BattleSpeedBlackboardKey(BattleSpeedBlackboardValue.MaxGameSpeed);
		float blackboardDataValue2 = SpeedServices.MainPlayer.GetBlackboardDataValue<float>(dataKey2);
		bool flag = false;
		if (blackboardDataValue || DoubleUtils.GreaterThan(blackboardDataValue2, 0.0))
		{
			flag = BattleSpeedExtensions.GetRealTeamGameSpeed(gamePlayModeType: SpeedServices.Modes.GetGamePlayModeByStageType(SpeedServices.FightRoot.StageInfo.Type), setting: SpeedServices.Settings, player: SpeedServices.MainPlayer) > blackboardDataValue2;
		}
		bool flag2 = false;
		if (mFightRoot.HasFightRoot && (Object)(object)mFightRoot.Fight != (Object)null)
		{
			MyFight fight = mFightRoot.Fight;
			if (((IBattleSpeedFightComponent)fight.Component) != null)
			{
				flag2 = ((IBattleSpeedFightComponent)fight.Component).FightCreateMode == FightCreateModeType.Match;
			}
		}
		bool flag3 = ((SpeedServices.MainPlayer.IsBattleAccelerateLimited() || SpeedServices.MainTeam != null) | flag2) || (mFightRoot.HasFightRoot && SpeedServices.FightRoot.StageInfo.JoinInMiddle) || (SpeedServices.Players.GameData.GameCharacter != null && SpeedServices.Players.GameData.GameCharacter.Character.IsMember) || (mFightRoot.HasFightRoot && IsSpecialStage(SpeedServices.FightRoot.StageInfo.Type));
		if (!blackboardDataValue | flag)
		{
			return !flag3;
		}
		return false;
	}

	private bool IsSpecialStage(StageType stageType)
	{
		if (SpeedServices.Stages.IsTeamChallengeStage(stageType))
		{
			return true;
		}
		if (SpeedServices.Stages.IsDomainTeamChallengeStage(stageType))
		{
			return true;
		}
		return false;
	}
}

}
