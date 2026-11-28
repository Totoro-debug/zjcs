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

public enum GamePlayModeType
{
	None,
	DailyDungeon,
	SecretArea,
	VoidFissure,
	Roadblock,
	ExploreBossTeam,
	DemonInvade,
	TeamChallenge,
	BattleStele,
	JointStrike,
	ActivityFestivalBoss,
	BattleRoyale,
	RecordPlayback,
	FreeBattle,
	ActivityDomainBoss,
	ActivityDomainFunnyBoss,
	ActivityGame,
	TeamChallenge2v2,
	TeamChallenge4v4,
	HideAndSeek,
	LegionPlunder,
	FootballCollision,
	DoubleKitchen,
	HideAndSeekZombie
}

}
