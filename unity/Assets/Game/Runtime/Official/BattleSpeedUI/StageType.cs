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

public enum StageType
{
	None = 0,
	Main = 1,
	SecretArea = 2,
	DemonBattlefield = 3,
	PlayerDuel = 4,
	GemMopUp = 5,
	MapSkill = 6,
	MapGem = 7,
	VoidFissure = 8,
	MapDemonBattle = 9,
	MapExploreBoss = 10,
	DailyDungeon = 11,
	LegionBoss = 12,
	DemonInvade = 13,
	DemonKing = 14,
	ChallengeStory = 16,
	MapTreasureBattle = 17,
	NormalMaterial = 18,
	SkillSeniorMaterialBattle = 19,
	MapNormalMonster = 20,
	MapEliteMonster = 21,
	MapBoss = 22,
	MapSecretArea = 23,
	PVPDebugTest = 24,
	NormalMaterialMopUp = 25,
	Ruin = 26,
	StoneCastle = 27,
	Arena = 28,
	BattleStele = 29,
	Arrest = 30,
	Emergency = 31,
	BattleDebug = 32,
	RecordFight = 33,
	LegionFight = 34,
	JointStrike = 35,
	ActivityFestivalBoss = 36,
	MultiGroupRivalry = 37,
	KoNoSuBaCommonStage = 38,
	StoryFight = 40,
	NpcAdventure = 41,
	ActivityDifficultyChallenge = 42,
	DamageTest = 43,
	TeamChallenge2V2 = 44,
	TeamChallenge4V4 = 45,
	DomainTeamChallenge2V2 = 46,
	DomainTeamChallenge4V4 = 47,
	BattleRoyale = 101,
	ActivityDomainBoss = 102,
	ActivityFunnyBoss = 103,
	FreeBattle = 500,
	LegionPlunder = 600,
	Test = 1000
}

}
