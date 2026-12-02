// Original task queries, key identities and enum values; injected cumulative player/forest owners.
using System; using System.Collections.Generic; using System.ComponentModel;
namespace Zjcs.Official.TreasureTaskRules {
public interface ITreasureTaskPlayer { T GetBlackboardDataValue<T>(BlackboardDataKey key); }
public enum BlackboardDataType
{
	None,
	CostItem,
	GetItem,
	GetItemType,
	SkillScoreCount,
	OpenElementChestCount,
	StageWinCount,
	JoinSecretAreaDayCount,
	JoinJointStrikeDayCount,
	ShopScoreCount,
	PreciousChestScoreCount,
	TreasureLevelCount,
	TreasureStarCount,
	GemMergeCount,
	EquipSplitCount,
	VoidFissureAwardCount,
	MaxCombatRating,
	SkillGachaScoreCount,
	MapExploreData,
	EquipLevel,
	GameEndResult,
	BattleStatus,
	SkillRankUpTimes,
	MaxSkillRank,
	DailyDungeonGetRewardCount,
	LegionBossBattleCount,
	PlayerData,
	ChatReadData,
	TeamChallengeJoin,
	TeamChallengeGuess,
	MapLogicEntityEnd,
	MapGameTotalCount,
	GetItemFromSource,
	ShopBuyCount,
	TaskCompleteTimes,
	FurnitureTotalLevel,
	SkillGacha,
	VoidFissureWinCount,
	DailyDungeonWinCount,
	EquipSplitTimes,
	DailyDungeonDifficultyCount,
	FriendGachaScoreCount,
	SkillSeniorGachaScoreCount,
	SkillSeniorGacha,
	FriendGacha,
	PetGachaScoreCount,
	MopUpBreak,
	SkillMaxLevel,
	PetMaxLevel,
	PetMaxAbility,
	PetMaxExpCost,
	PetGroupMaxCombatRating,
	ArenaChallengeCount,
	PerciousChestGacha,
	WeeklyVoidFissureAwardCount,
	WeeklySecretAreaAwardCount,
	GameDestroyMonsterKind,
	TradingPostBuyItemCount,
	TradingPostListItemCount,
	HolyBeastTrialCount,
	DailyDungeonPrivateMapReward,
	ActivityAboutToCloseMailRecived,
	LegionFightJoinBattleCount,
	LegionFightJoinCount,
	TreasureTimeSandCostItem,
	DailyDungeonBattleCount,
	ShopBuyCountById,
	ChallengeStageCount,
	ExploreTimes,
	MopUpCount,
	SecretAreaRewardAccept,
	NpcAdventureTravelFinishedCount,
	NpcAdventureStartTravelCount,
	EnterChallengeStageCount,
	HomeVisitShopBuyCount,
	LegionDonateCount,
	SkillEnhancedGachaScoreCount
}
public enum EquipPos
{
	Weapon = 10,
	Helmet,
	Clothes,
	Boot,
	SecondWeapon
}
public enum SourceOperate
{
	[Description("空来源，占位")]
	None = -1,
	[Description("游戏结束奖励")]
	GameEnd = 0,
	[Description("世界地图奖励")]
	WorldStageAward = 1,
	[Description("世界地图营地奖励")]
	WorldStageCampAward = 2,
	[Description("初始化角色时直接给予的")]
	PlayerInit = 3,
	[Description("世界地图提交道具")]
	WorldSubmitCost = 4,
	[Description("物品合成")]
	ItemMerge = 5,
	[Description("技能升级")]
	SkillLevelUp = 6,
	[Description("技能合成")]
	SkillMerge = 7,
	[Description("技能进阶")]
	SkillRankUp = 8,
	[Description("玩家升级")]
	PlayerLevelUp = 9,
	[Description("突破境界")]
	PlayerUpgrade = 10,
	[Description("关卡消耗")]
	StageStart = 11,
	[Description("素材扫荡")]
	MopUp = 12,
	[Description("武器升级")]
	EquipLevelUp = 13,
	[Description("武器突破")]
	EquipUpgrade = 14,
	[Description("法宝精炼")]
	EquipRefine = 15,
	[Description("开宝箱")]
	OpenChest = 16,
	[Description("物品分解")]
	ItemSplit = 17,
	[Description("成就奖励")]
	Achievement = 18,
	[Description("挂机奖励")]
	HangUp = 19,
	[Description("gm给东西")]
	GmGive = 20,
	[Description("探索消耗消耗")]
	ExploreCost = 21,
	[Description("宅邸果树")]
	FruitTree = 22,
	[Description("修复家具")]
	RepairFurniture = 23,
	[Description("宅邸随机奖励")]
	HomeRandomReward = 24,
	[Description("宅邸家具升级")]
	FurnitureLevelUp = 25,
	[Description("探索度奖励")]
	WorldProgress = 26,
	[Description("固定奖励")]
	FixedReward = 27,
	[Description("快速挂机")]
	FastHangUp = 28,
	[Description("探索消耗消耗返还")]
	ExploreCostReturn = 29,
	[Description("治疗")]
	Cure = 30,
	[Description("对局协助")]
	GameAssist = 31,
	[Description("组队协助额外奖励")]
	TeamAssist = 32,
	[Description("兑换码奖励")]
	RedeemCode = 33,
	[Description("合成灵宝")]
	TreasureMerge = 34,
	[Description("合成升星、升华")]
	TreasureStarUp = 35,
	[Description("宝具升级")]
	TreasureLevelup = 36,
	[Description("灵宝套装")]
	TreasureSuit = 37,
	[Description("刷新商店")]
	RefreshShop = 38,
	[Description("商店购买")]
	BuyFromShop = 39,
	[Description("每日签到奖励")]
	DailyReward = 40,
	[Description("地图提交物品")]
	StageSubmit = 41,
	[Description("收取邮件附件")]
	MailAttachment = 42,
	[Description("指引奖励")]
	GuideReward = 43,
	[Description("问卷奖励")]
	QuestionnaireReward = 44,
	[Description("地图采集")]
	StageTouch = 45,
	[Description("Stage 失败返还")]
	StageFailedReturn = 46,
	[Description("地区探索奖励")]
	RegionExploreAward = 47,
	[Description("探索奖励")]
	ExploreAward = 48,
	[Description("任务奖励")]
	TaskAward = 49,
	[Description("宝石合成")]
	GemMerge = 50,
	[Description("Game 失败返还")]
	GameFailedReturn = 51,
	[Description("领取友情币")]
	FriendCoin = 52,
	[Description("增加虚空裂隙奖励次数")]
	VoidFissureAddTimesCost = 53,
	[Description("虚空裂隙奖励")]
	VoidFissureAward = 54,
	[Description("宝具激活")]
	TreasureActivate = 56,
	[Description("使用改名卡")]
	UseChangeNameCard = 57,
	[Description("地图探索Boss奖励")]
	MapExploreBossAward = 58,
	[Description("创建公会消耗")]
	LegionCreate = 59,
	[Description("日常组队副本奖励")]
	DailyDungeonReward = 61,
	[Description("家园升级")]
	HomeLevelUp = 62,
	[Description("装备碎片合成")]
	EquipPieceMerge = 64,
	[Description("公会Boss首通奖励")]
	LegionBossFirstPassAward = 67,
	[Description("公会Boss参与奖励")]
	LegionBossJoinReward = 68,
	[Description("公会Boss击杀奖励")]
	LegionBossKillReward = 69,
	[Description("恶魔大君排名奖励")]
	DemonInvadeRankAward = 70,
	[Description("恶魔入侵击败恶魔奖励")]
	DemonInvadeDemonAward = 71,
	[Description("职业升级")]
	ProfessionUpgrade = 72,
	[Description("职业转换")]
	ProfessionChange = 73,
	[Description("职业晋级")]
	ProfessionPromote = 74,
	[Description("技能抽卡")]
	SkillGacha = 75,
	[Description("技能阶级奖励")]
	SkillRankReward = 76,
	[Description("挑战赛")]
	TeamChallenge = 77,
	[Description("上交物品")]
	HandInItem = 78,
	[Description("日常组队副本排行榜上榜奖励")]
	DailyDungeonTopReward = 79,
	[Description("使用增加委托任务物品")]
	UseAddDelegateItem = 80,
	[Description("公会改名")]
	LegionChangeName = 81,
	[Description("女神像激活奖励")]
	Goddess = 82,
	[Description("改变外观消耗")]
	ChangeAppearance = 83,
	[Description("付费奖励")]
	Pay = 84,
	[Description("连续战斗相关结算奖励")]
	SeriesAward = 85,
	[Description("友情抽奖")]
	FriendGacha = 86,
	[Description("高阶技能抽奖")]
	SkillSeniorGacha = 87,
	[Description("技能重置")]
	SkillReset = 88,
	[Description("料理配方")]
	CookingFormula = 89,
	[Description("料理制作")]
	Cooking = 90,
	[Description("使用料理")]
	UseCooking = 91,
	[Description("圣兽试炼每日阶梯奖励")]
	SecretAreaDailyAward = 92,
	[Description("地图圣兽奖励")]
	MapSecretAreaReward = 93,
	[Description("充值退款")]
	PayRefund = 94,
	[Description("月卡")]
	PeriodicCard = 95,
	[Description("钻石礼包")]
	PeriodicDiamondGift = 96,
	[Description("测试随机功能")]
	LuckyTest = 97,
	[Description("世界地图秘境奖励")]
	WorldStageSecretAreaAward = 98,
	[Description("物品附加奖励")]
	ItemAdditionAward = 99,
	[Description("神庙遗迹")]
	RuinAward = 100,
	[Description("幻装外观奖励")]
	AppendAppearanceReward = 101,
	[Description("转盘抽奖奖励")]
	WorldSpinnerLotteryAward = 102,
	[Description("地图圣遗物副本奖励")]
	WorldExploreTreasureStageAward = 103,
	[Description("古代石堡奖励")]
	StoneCastleReward = 104,
	[Description("赠送Npc礼物")]
	GiveNpcGift = 105,
	[Description("NPC 对话")]
	NpcDialogue = 106,
	[Description("竞技场刷新")]
	ArenaRefresh = 107,
	[Description("竞技场挑战")]
	ArenaFight = 108,
	[Description("竞技场解锁")]
	ArenaUnlock = 109,
	[Description("竞技场防守")]
	ArenaDefend = 110,
	[Description("首充")]
	FirstPay = 111,
	[Description("战令奖励")]
	BattlePass = 112,
	[Description("宠物抽奖")]
	PetGacha = 113,
	[Description("参与魔物讨伐")]
	ArrestPartIn = 114,
	[Description("魔物讨伐取得胜利")]
	ArrestDefeat = 115,
	[Description("累充奖励")]
	AccumulatedPayAward = 116,
	[Description("宠物喂养")]
	PetFeeding = 117,
	[Description("宠物能力升级")]
	PetUpgradeAbility = 118,
	[Description("宠物重置")]
	PetReset = 119,
	[Description("遗失的女神像")]
	LostGoddess = 120,
	[Description("竞技场赛季奖励")]
	ArenaSeason = 121,
	[Description("竞技场购买物品")]
	ArenaBuy = 122,
	[Description("社群奖励")]
	CommunityReward = 123,
	[Description("活动付费礼包")]
	ActivityPayGift = 124,
	[Description("活跃付费奖励")]
	ActivePayReward = 125,
	[Description("幻兽碎片合成")]
	PetPieceMerge = 126,
	[Description("任务扣除")]
	TaskCost = 127,
	[Description("周期礼包免费")]
	PeriodicPayGiftFree = 128,
	[Description("抽奖品质附赠")]
	GachaAddition = 129,
	[Description("公会领地挂机")]
	LegionMapHangUp = 130,
	[Description("公会领地工具租借")]
	LegionMapToolRent = 131,
	[Description("快捷购买")]
	QuickBuy = 132,
	[Description("免费果实")]
	FreeFruit = 133,
	[Description("道具碎片合成")]
	ItemPieceMerge = 134,
	[Description("Npc档案奖励")]
	NpcProfileReward = 135,
	[Description("装备打孔消耗")]
	EquipUnlockInlaySiteCosts = 136,
	[Description("对话奖励")]
	Dialog = 137,
	[Description("七日任务")]
	SevenDayTask = 138,
	[Description("宝石高阶合成")]
	GemHighRankMerge = 139,
	[Description("交易行上架物品")]
	TradingPostList = 140,
	[Description("交易行购买物品消耗")]
	TradingPostBuyCost = 141,
	[Description("交易行购买物品获得")]
	TradingPostBuyGet = 142,
	[Description("交易行下架物品")]
	TradingPostDelist = 144,
	[Description("商会账本领取道具")]
	TradeLedgerReceive = 145,
	[Description("拍卖行上架")]
	AuctionSell = 146,
	[Description("拍卖行下架")]
	AuctionCancelSell = 147,
	[Description("拍卖行出价")]
	AuctionBid = 148,
	[Description("拍卖行出价被超越")]
	AuctionBidExceed = 149,
	[Description("拍卖成交")]
	AuctionSold = 150,
	[Description("拍卖行上架失败回退")]
	AuctionSellRollback = 151,
	[Description("击破素材物品")]
	MopUpBreak = 152,
	[Description("日常组队副本购买次数消耗")]
	DailyDungeonBuyCountCost = 153,
	[Description("移除过期物品")]
	RemoveExpiredItems = 154,
	[Description("圣兽试炼首杀奖励")]
	SecretAreaFirstBloodAward = 155,
	[Description("游戏评分奖励")]
	StoreReviewAward = 156,
	[Description("突发事件关卡掉落")]
	Emergency = 157,
	[Description("解密游戏快捷通关")]
	MiniGameQuickPass = 158,
	[Description("幻想阶梯奖励")]
	DemonBattlefield = 160,
	[Description("装备宝石")]
	TakeOnGem = 161,
	[Description("脱下宝石")]
	TakeOffGem = 162,
	[Description("幻装礼包")]
	AppearanceGift = 163,
	[Description("宾果活动轮次奖励")]
	BingoActivityRoundAward = 164,
	[Description("命运果实探索奖励")]
	WorldExploreAward = 165,
	[Description("恶魔大君排名奖励")]
	DemonInvadeStepAward = 166,
	[Description("恶魔大君首次挑战奖励")]
	DemonInvadeFirstChallengeAward = 167,
	[Description("创作者招募奖励")]
	CreatorRecruitAward = 168,
	[Description("扫荡素材轮换")]
	MopUpMaterialChange = 169,
	[Description("蓝色品质国度扭蛋机祈愿")]
	BlueTreasureGacha = 170,
	[Description("紫色品质国度扭蛋机祈愿")]
	PurpleTreasureGacha = 171,
	[Description("橙色品质国度扭蛋机祈愿")]
	OrangeTreasureGacha = 172,
	[Description("金色品质国度扭蛋机祈愿")]
	GoldTreasureGacha = 173,
	[Description("火元素扭蛋机祈愿")]
	FireTreasureGacha = 174,
	[Description("水元素扭蛋机祈愿")]
	WaterTreasureGacha = 175,
	[Description("风元素扭蛋机祈愿")]
	WindTreasureGacha = 176,
	[Description("光元素扭蛋机祈愿")]
	LightTreasureGacha = 177,
	[Description("暗元素扭蛋机祈愿")]
	DarkTreasureGacha = 178,
	[Description("宾果活动网格奖励")]
	BingoActivityGridAward = 179,
	[Description("宾果活动连线奖励")]
	BingoActivityLineAward = 180,
	[Description("WebGM")]
	WebGM = 181,
	[Description("谜题活动通过奖励")]
	ActivityPuzzleAward = 182,
	[Description("宝石分解")]
	GemRecycle = 183,
	[Description("装备柜放入")]
	EquipCabinetPutIn = 184,
	[Description("装备柜取出")]
	EquipCabinetTakeOut = 185,
	[Description("祝福经验")]
	BlessExp = 186,
	[Description("命运星象")]
	AstrologicalDestiny = 187,
	[Description("刮卡活动奖励")]
	ActivityScratchCardAward = 188,
	[Description("补充数目为负数的过期物品到0")]
	ReplenishExpiredItems = 189,
	[Description("幻想阶梯压制")]
	DemonBattlefieldSuppress = 190,
	[Description("剧情提交物品")]
	StoryHandInAward = 200,
	[Description("交易行发起求购物品")]
	TradingPostInitiateRequest = 201,
	[Description("交易行取消求购物品")]
	TradingPostCancelRequest = 202,
	[Description("合服预告奖励")]
	ServerMergePreview = 203,
	[Description("公会捐献")]
	LegionDonate = 204,
	[Description("公会挂机交互")]
	LegionMapHangUpInteraction = 205,
	[Description("付费返利奖励")]
	PayRebate = 206,
	[Description("签到活动")]
	ActivitySign = 207,
	[Description("节日关卡活动")]
	ActivityFestivalStage = 208,
	[Description("异步公会战战斗奖励")]
	LegionFightBattle = 209,
	[Description("异步公会战结算奖励")]
	LegionFightResult = 210,
	[Description("异步公会战战区重置奖励")]
	LegionFightRankReset = 211,
	[Description("幻装礼包免费奖励")]
	AppearanceGiftFreeAward = 212,
	[Description("异步公会战贡献度")]
	LegionFightContribution = 213,
	[Description("拼图奖励")]
	Jigsaw = 214,
	[Description("移除过期活动物品")]
	RemoveExpiredActivityItems = 215,
	[Description("联合突袭每日阶梯奖励")]
	JointStrikeDailyAward = 216,
	[Description("预购奖励")]
	PrePayGift = 217,
	[Description("成长基金")]
	ActivityGrowthFund = 218,
	[Description("使用月卡")]
	UsePeriodCardItem = 219,
	[Description("道具回收")]
	GiftRecycle = 220,
	[Description("NPC结识")]
	NpcMeet = 221,
	[Description("独立地图奖励")]
	AloneMapAward = 222,
	[Description("联动拼图任务")]
	LinkagePuzzleTask = 223,
	[Description("聊天表情解锁")]
	ChatEmojiUnlock = 224,
	[Description("活动抽奖")]
	ActivityGacha = 225,
	[Description("一次性奖励")]
	OnceReward = 226,
	[Description("活动节日Boss挑战奖励")]
	ActivityFestivalBossBattleReward = 227,
	[Description("活动节日Boss摧毁奖励")]
	ActivityFestivalBossDestroyReward = 228,
	[Description("活动节日小游戏奖励")]
	FestivalMinigame = 229,
	[Description("自由转职")]
	FreedomChangeProfeesion = 230,
	[Description("装备洗炼")]
	EquipPurify = 231,
	[Description("装备继承")]
	EquipInherit = 232,
	[Description("活动收集道具奖励")]
	ActivityFestivalCollectReward = 233,
	[Description("活动收集道具过期")]
	ActivityFestivalCollectExpired = 234,
	[Description("物品交换扣除")]
	ItemSwapCost = 235,
	[Description("物品交换获得")]
	ItemSwapGet = 236,
	[Description("音乐Live签到")]
	ActivityLiveSignUp = 237,
	[Description("音乐Live音符获取")]
	ActivityLivePhonetic = 238,
	[Description("赛季排名奖励")]
	SeasonTopAward = 239,
	[Description("音乐Live应援")]
	ActivityLiveSupport = 240,
	[Description("联合突袭历战奖励")]
	JointStrikeHistoricalRecordAward = 241,
	[Description("活动抽奖次数奖励")]
	ActivityGachaTimesAward = 242,
	[Description("活动免费礼包")]
	ActivityFreeAwardGift = 243,
	[Description("选择周期性交互结果")]
	OptionPeriodicityInteraction = 244,
	[Description("活动三消游戏")]
	ActivityMatch3Game = 245,
	[Description("活动三消游戏分数档位奖励")]
	ActivityMatch3GameScoreSegment = 246,
	[Description("宝箱/碎片兑换随机古遗物")]
	RandomTreasureExchange = 247,
	[Description("界域挑战赛")]
	DomainTeamChallenge = 248,
	[Description("羁绊冒险旅行刷新消耗")]
	NpcAdventureTravelRefreshCost = 249,
	[Description("羁绊冒险旅行完成奖励")]
	NpcAdventureTravelFinishedReward = 250,
	[Description("羁绊冒险旅行刷新景点初始化")]
	NpcAdventureTravelRefreshInit = 251,
	[Description("星海巡游彩蛋奖励")]
	MapGalaxyEggAward = 252,
	[Description("星海巡游通讯器奖励")]
	MapGalaxyStoryAward = 253,
	[Description("异步交换-设置道具")]
	AsyncItemSwapConfig = 254,
	[Description("异步交换-交换道具")]
	AsyncItemSwapSwap = 255,
	[Description("异步交换-领取交换道具")]
	AsyncItemSwapTakeSwapped = 256,
	[Description("异步交换-领取返还道具")]
	AsyncItemSwapTakeReturn = 257,
	[Description("宣传活动")]
	AdvertActivity = 258,
	[Description("发放默认家具皮肤道具")]
	DefaultFurnitureSkin = 259,
	[Description("活动跳跃游戏")]
	ActivityJumpGame = 260,
	[Description("活动跳跃游戏分数档位奖励")]
	ActivityJumpGameScoreSegment = 261,
	[Description("无限挑战关卡活动每日奖励")]
	ActivityDifficultyChallengeDailyReward = 262,
	[Description("无限挑战关卡活动热度奖励")]
	ActivityDifficultyChallengeStepReward = 263,
	[Description("无限挑战关卡活动热度特殊奖励")]
	ActivityDifficultyChallengeSpecialStepReward = 264,
	[Description("道具自动回收")]
	AutoRecycleItem = 265,
	[Description("大乱斗-普通奖励")]
	BattleRoyaleNormalAward = 266,
	[Description("大乱斗-普通奖励")]
	BattleRoyaleExtraAward = 267,
	[Description("奖励找回")]
	AwardRetrieve = 268,
	[Description("奖励找回消耗")]
	AwardRetrieveCost = 269,
	[Description("活动额外特殊奖励")]
	ActivitySpecifyAward = 270,
	[Description("发放默认家园主题皮肤道具")]
	DefaultHomeThemeSkin = 271,
	[Description("活动界域boss击杀次数奖励")]
	ActivityDomainBossKilledAward = 272,
	[Description("活动界域boss每日挑战奖励")]
	ActivityDomainBossDailyChallengeAward = 273,
	[Description("活动联机小游戏奖励")]
	ActivityGameAward = 274,
	[Description("地图烟花")]
	MapFirework = 275,
	[Description("羁绊冒险位阶压制")]
	NpcAdventureRankSuppression = 276,
	[Description("宠物能力升级返还")]
	PetUpgradeAbilityReturn = 277,
	[Description("联通助力免费奖励")]
	PlanesMergeFreeReward = 278,
	[Description("自动领取的床经验奖励")]
	AutoReceiveBedExp = 279,
	[Description("地图春节大奖")]
	MapSpringFestivalGrandPrize = 280,
	[Description("活动发红包")]
	ActivityRedPacket = 281,
	[Description("发放默认家园环境皮肤道具")]
	DefaultHomeEnvironmentSkin = 282,
	[Description("发送祝福贺卡")]
	HomeVisitSendBlessingCard = 283,
	[Description("领取祝福贺卡奖励")]
	HomeVisitReceiveBlessingCardAward = 284,
	[Description("活动限时礼包免费奖励")]
	ActivityLimitedTimeGiftFreeAward = 285,
	[Description("Npc天赋树激活天赋点")]
	NpcTalentTreeActiveNode = 286,
	[Description("Npc天赋树将礼物转换为天赋点")]
	NpcTalentTreeTransformGiftToTalentPoint = 287,
	[Description("Npc天赋树重置天赋点")]
	NpcTalentTreeResetPoint = 288,
	[Description("赛季解锁签到")]
	SeasonSign = 289,
	[Description("装备词条替换")]
	EquipPropReplace = 290,
	[Description("Debug")]
	Debug = 291,
	[Description("小推车挂机等级重置消耗")]
	ResetHangUpLevelCost = 292,
	[Description("小推车挂机等级重置返还")]
	ResetHangUpLevelAward = 293,
	[Description("活动商店免费礼包")]
	ActivityShopFreeItem = 294,
	[Description("家园拜访商店购买")]
	HomeVisitShopBuy = 295,
	[Description("家园拜访商店购买失败回退")]
	HomeVisitShopBuyFailRet = 296,
	[Description("公会领地挂机掠夺")]
	LegionMapHangUpPlunder = 297,
	[Description("公会领地驱赶掠夺")]
	LegionMapHangUpResistPlunder = 298,
	[Description("躲猫猫获胜奖励")]
	HideAndSeekWinAward = 299,
	[Description("躲猫猫捉人额外奖励")]
	HideAndSeekCatchExtraAward = 300,
	[Description("躲猫猫完成任务额外奖励")]
	HideAndSeekTaskExtraAward = 301,
	[Description("幻梦共舞")]
	ActivityDreamDance = 302,
	[Description("周年庆地图修复提交材料消耗")]
	AnniversaryMapBuildCost = 303,
	[Description("周年庆地图修复提交奖励")]
	AnniversaryMapBuildReward = 304,
	[Description("周年庆地图全部建造完成奖励")]
	AnniversaryMapBuildCompletionReward = 305,
	[Description("趣味boss宝箱奖励")]
	ActivityDomainFunnyBossChestAward = 306,
	[Description("趣味boss伤害奖励")]
	ActivityDomainFunnyBossDailyStepAward = 307,
	[Description("躲猫猫基础奖励")]
	HideAndSeekBaseAward = 308,
	[Description("躲猫猫躲藏者未被抓额外奖励")]
	HideAndSeekUncatchedExtraAward = 309,
	[Description("知识问答活动关卡通关奖励")]
	ActivityKnowledgeQuizStageReward = 310,
	[Description("知识问答活动协助帮答奖励")]
	ActivityKnowledgeQuizAssistReward = 311,
	[Description("公会领地驱赶掠夺成功奖励")]
	LegionMapHangUpResistPlunderSuccess = 312,
	[Description("聊天动作解锁")]
	ChatActionUnlock = 313,
	[Description("乐队经营LIVE人气奖励")]
	BandLiveActivity = 314,
	[Description("一键通关拼图")]
	JigsawFastComplete = 315,
	[Description("客户端版本更新活动奖励")]
	ClientVersionUpdateActivityAward = 316,
	[Description("公会领地挂机保底掠夺")]
	LegionMapHangUpProtectPlunder = 317,
	[Description("交易行订单过期")]
	TradingPostExpired = 318,
	[Description("拍卖行订单过期")]
	AuctionExpired = 319,
	[Description("今日运势翻牌道具奖励")]
	ActivityDailyFortuneFlipAward = 322,
	[Description("躲猫猫存活代币")]
	HideAndSeekSurviveCoin = 324,
	[Description("躲猫猫活到结束额外代币")]
	HideAndSeekSurviveToEndExtraCoin = 325,
	[Description("躲猫猫丧尸抓人自得代币")]
	HideAndSeekZombieCatchCoinSelf = 326,
	[Description("躲猫猫丧尸抓人抓捕者分成代币")]
	HideAndSeekZombieCatchCoinSeeker = 327,
	[Description("存钱罐打破领取奖励")]
	ActivityPiggyBankReward = 330,
	[Description("存钱罐条件奖励")]
	ActivityPiggyBankConditionReward = 331,
	[Description("存钱罐存入")]
	ActivityPiggyBankSave = 332,
	[Description("存钱罐等级奖励")]
	ActivityPiggyBankLevelReward = 333,
	[Description("公会领地挂机掠夺券消耗")]
	LegionMapHangUpPlunderTicket = 340,
	[Description("优惠码支付")]
	RedeemCodePay = 10001,
	[Description("剧情战斗")]
	StoryFight = 10050,
	[Description("丰盈祈愿抽卡")]
	SkillEnhancedGacha = 341
}
public enum BattleEventType
{
	Crit,
	Block,
	BeCrit,
	BeBlock,
	Cure,
	Summon,
	SummonDie,
	StatusTrigger
}
public enum MapEntityWorldStageType
{
	None = 0,
	Monster = 1,
	Building = 2,
	SecretArea = 3,
	NPC = 4,
	Touch = 5,
	SmeltMaterial = 6,
	CookingMaterial = 7,
	NormalMonster = 101,
	EliteMonster = 102,
	BossMonster = 103,
	GodMonster = 104,
	EvilBreath = 105,
	DemonKing = 106,
	Camp = 107,
	ChestMonster = 108,
	Entry = 201,
	Goddess = 202,
	DreamLand = 203,
	Gate = 204,
	Stele = 205,
	Contraption = 206,
	WorldShop = 207,
	PuzzlePlatform = 208,
	PuzzleTerminal = 209,
	VoidFissure = 211,
	DailyDungeon = 212,
	Arena = 214,
	MapExploreStage = 215,
	Witch = 216,
	LostGoddess = 217,
	BattleStele = 218,
	JointStrike = 219,
	SpinnerLottery = 221,
	PersonalizedStele = 222,
	HeroStatue = 223,
	LinkageStele = 224,
	GoldMine = 301,
	IronMine = 302,
	SandMine = 303,
	MonsterCave = 304,
	StoneCastle = 305,
	SkillTemple = 306,
	Trader = 401,
	MapExploreBoss = 402,
	ProfessionTutor = 403,
	TeamChallengeNpc = 404,
	NationTrader = 405,
	TouchHpGrass = 501,
	TouchGold = 502,
	TouchIron = 503,
	TouchSand = 504,
	TouchRank = 505,
	TouchStone = 506,
	TouchWood = 507,
	TouchTreehole = 508,
	TouchPot = 509,
	TouchTreevine = 510,
	TouchDiamond = 511,
	TouchGem = 512,
	TouchPetfood = 513,
	TouchCard = 514,
	TouchCook = 515,
	TouchOthers = 519,
	Box = 521,
	FornitureKey = 522,
	Equip = 523,
	Skill = 524,
	Treasure = 525,
	TapGold = 601,
	TapIron = 602,
	TapSand = 603,
	TapHpGrass = 701,
	TapRank = 702
}
public enum TaskType
{
	Normal = 0,
	Daily = 1,
	Weekly = 2,
	Event = 3,
	Profession = 4,
	Branch = 5,
	Delegate = 6,
	BattlePassDaily = 7,
	BattlePassWeekly = 8,
	BattlePassSeason = 9,
	Main = 10,
	PayActivityJump = 11,
	PayActivitySeason = 12,
	PayActivityDaily = 13,
	PayActivityWeekly = 14,
	SevenDayTask = 15,
	BingoActivityWeekly = 16,
	BingoActivityDaily = 17,
	BingoActivitySeason = 18,
	ScratchCardActivityWeekly = 19,
	ScratchCardActivityDaily = 20,
	ScratchCardActivitySeason = 21,
	ScratchCardActivityMain = 22,
	Map15GroupDaily = 23,
	ActivityGrowthFund = 24,
	ActivtiySeaasonBadge = 25,
	LinkagePuzzleTask = 26,
	ActivityTaskSeason = 27,
	ActivityTaskDaily = 28,
	ActivityTaskWeekly = 29,
	PayActivityOnce = 30,
	BingoActivityOnce = 31,
	ActivityTaskOnce = 32,
	MusicFestival = 33,
	MapConsumingEvent = 34,
	AchievementTitle = 35,
	ActivityPayRebate = 36,
	CelebrationAlbum = 37,
	PiggyBank = 38,
	All = 9999
}
public class BlackboardDataKey
{
	public BlackboardDataType BlackboardDataType;

	public const string kDefaultParamsKey = "ALL";
	public virtual string ParamsKey { get; } = "ALL";

	public BlackboardDataKey()
	{
	}

	public BlackboardDataKey(BlackboardDataType type)
	{
		BlackboardDataType = type;
	}

	public override bool Equals(object obj)
	{
		if (!(obj is BlackboardDataKey blackboardDataKey))
		{
			return false;
		}
		return BlackboardDataType == blackboardDataKey.BlackboardDataType;
	}

	public override int GetHashCode()
	{
		return BlackboardDataType.GetHashCode();
	}

	

	public override string ToString()
	{
		return $"{BlackboardDataType}_{ParamsKey}";
	}

	
}

public class BlackboardDataKeyEquipSplitTimes : BlackboardDataKey
{
	public EquipPos EquipPos;
	public override string ParamsKey => EquipPos.ToString();

	public BlackboardDataKeyEquipSplitTimes()
		: base(BlackboardDataType.EquipSplitTimes)
	{
	}

	public BlackboardDataKeyEquipSplitTimes(EquipPos equipPos)
		: this()
	{
		EquipPos = equipPos;
	}

	public override bool Equals(object obj)
	{
		if (!(obj is BlackboardDataKeyEquipSplitTimes blackboardDataKeyEquipSplitTimes))
		{
			return false;
		}
		if (BlackboardDataType == blackboardDataKeyEquipSplitTimes.BlackboardDataType)
		{
			return EquipPos == blackboardDataKeyEquipSplitTimes.EquipPos;
		}
		return false;
	}

	public override int GetHashCode()
	{
		return base.GetHashCode() ^ EquipPos.GetHashCode();
	}

	
}

public class BlackboardDataKeyEquipLevel : BlackboardDataKey
{
	public EquipPos EquipPos;
	public override string ParamsKey => EquipPos.ToString();

	public BlackboardDataKeyEquipLevel()
		: base(BlackboardDataType.EquipLevel)
	{
	}

	public BlackboardDataKeyEquipLevel(EquipPos type)
		: this()
	{
		EquipPos = type;
	}

	public override bool Equals(object obj)
	{
		if (!(obj is BlackboardDataKeyEquipLevel blackboardDataKeyEquipLevel))
		{
			return false;
		}
		if (BlackboardDataType == blackboardDataKeyEquipLevel.BlackboardDataType)
		{
			return EquipPos == blackboardDataKeyEquipLevel.EquipPos;
		}
		return false;
	}

	public override int GetHashCode()
	{
		return base.GetHashCode() ^ EquipPos.GetHashCode();
	}

	
}

public class BlackboardDataKeyCostItem : BlackboardDataKey
{
	public int ItemId;
	public SourceOperate? SourceOperate;
	public override string ParamsKey
	{
		get
		{
			if (!SourceOperate.HasValue)
			{
				return string.Format("{0}_{1}", ItemId, "ALL");
			}
			return $"{ItemId}_{SourceOperate.Value}";
		}
	}

	public BlackboardDataKeyCostItem()
		: base(BlackboardDataType.CostItem)
	{
	}

	public BlackboardDataKeyCostItem(int itemId, SourceOperate? sourceOperate)
		: this()
	{
		ItemId = itemId;
		SourceOperate = sourceOperate;
	}

	public override bool Equals(object obj)
	{
		if (!(obj is BlackboardDataKeyCostItem blackboardDataKeyCostItem))
		{
			return false;
		}
		if (BlackboardDataType == blackboardDataKeyCostItem.BlackboardDataType && ItemId == blackboardDataKeyCostItem.ItemId)
		{
			return SourceOperate == blackboardDataKeyCostItem.SourceOperate;
		}
		return false;
	}

	public override int GetHashCode()
	{
		if (SourceOperate.HasValue)
		{
			return base.GetHashCode() ^ ItemId.GetHashCode() ^ SourceOperate.Value.GetHashCode();
		}
		return base.GetHashCode() ^ ItemId.GetHashCode();
	}

	

	
}

public class BlackboardDataKeyGameEndResult : BlackboardDataKey
{
	public int MapClassId;
	public bool IsWin;
	public override string ParamsKey => $"{MapClassId}_{IsWin}";

	public BlackboardDataKeyGameEndResult()
		: base(BlackboardDataType.GameEndResult)
	{
	}

	public BlackboardDataKeyGameEndResult(int mapClassId, bool isWin)
		: this()
	{
		MapClassId = mapClassId;
		IsWin = isWin;
	}

	public override bool Equals(object obj)
	{
		if (!(obj is BlackboardDataKeyGameEndResult blackboardDataKeyGameEndResult))
		{
			return false;
		}
		if (BlackboardDataType == blackboardDataKeyGameEndResult.BlackboardDataType && MapClassId == blackboardDataKeyGameEndResult.MapClassId)
		{
			return IsWin == blackboardDataKeyGameEndResult.IsWin;
		}
		return false;
	}

	public override int GetHashCode()
	{
		return base.GetHashCode() ^ MapClassId.GetHashCode() ^ IsWin.GetHashCode();
	}

	
}

public class BlackboardDataKeyBattleStatus : BlackboardDataKey
{
	public BattleEventType BattleEventType;
	public int StatusId;
	public override string ParamsKey => $"{BattleEventType}_{StatusId}";

	public BlackboardDataKeyBattleStatus()
		: base(BlackboardDataType.BattleStatus)
	{
	}

	public BlackboardDataKeyBattleStatus(BattleEventType type, int statusId)
		: this()
	{
		BattleEventType = type;
		StatusId = statusId;
	}

	public override bool Equals(object obj)
	{
		if (!(obj is BlackboardDataKeyBattleStatus blackboardDataKeyBattleStatus))
		{
			return false;
		}
		if (BlackboardDataType == blackboardDataKeyBattleStatus.BlackboardDataType && BattleEventType == blackboardDataKeyBattleStatus.BattleEventType)
		{
			return StatusId == blackboardDataKeyBattleStatus.StatusId;
		}
		return false;
	}

	public override int GetHashCode()
	{
		return base.GetHashCode() ^ BattleEventType.GetHashCode() ^ StatusId.GetHashCode();
	}

	
}

public class BlackboardDataKeyMapExploreData : BlackboardDataKey
{
	public int MapClassId;
	public int Region;
	public int MapVisibility;
	public MapEntityWorldStageType MapEntityWorldStageType;
	public bool SpawnOrEnd;
	public override string ParamsKey => $"{MapClassId}_{Region}_{MapVisibility}_{MapEntityWorldStageType}_{SpawnOrEnd}";

	public BlackboardDataKeyMapExploreData()
		: base(BlackboardDataType.MapExploreData)
	{
	}

	public BlackboardDataKeyMapExploreData(int mapClassId, int region, int visibility, MapEntityWorldStageType type, bool spawnOrEnd)
		: this()
	{
		MapClassId = mapClassId;
		Region = region;
		MapVisibility = visibility;
		MapEntityWorldStageType = type;
		SpawnOrEnd = spawnOrEnd;
	}

	public override bool Equals(object obj)
	{
		if (!(obj is BlackboardDataKeyMapExploreData blackboardDataKeyMapExploreData))
		{
			return false;
		}
		if (BlackboardDataType == blackboardDataKeyMapExploreData.BlackboardDataType && MapClassId == blackboardDataKeyMapExploreData.MapClassId && Region == blackboardDataKeyMapExploreData.Region && MapVisibility == blackboardDataKeyMapExploreData.MapVisibility && MapEntityWorldStageType == blackboardDataKeyMapExploreData.MapEntityWorldStageType)
		{
			return SpawnOrEnd == blackboardDataKeyMapExploreData.SpawnOrEnd;
		}
		return false;
	}

	public override int GetHashCode()
	{
		return base.GetHashCode() ^ MapClassId.GetHashCode() ^ Region.GetHashCode() ^ MapVisibility.GetHashCode() ^ MapEntityWorldStageType.GetHashCode() ^ SpawnOrEnd.GetHashCode();
	}

	
}

public class BlackboardDataKeyGameDestroyMonsterKind : BlackboardDataKey
{
	public MapEntityWorldStageType MonsterKindType;
	public override string ParamsKey => MonsterKindType.ToString();

	public BlackboardDataKeyGameDestroyMonsterKind()
		: base(BlackboardDataType.GameDestroyMonsterKind)
	{
	}

	public BlackboardDataKeyGameDestroyMonsterKind(MapEntityWorldStageType type)
		: this()
	{
		MonsterKindType = type;
	}

	public override bool Equals(object obj)
	{
		if (!(obj is BlackboardDataKeyGameDestroyMonsterKind blackboardDataKeyGameDestroyMonsterKind))
		{
			return false;
		}
		if (BlackboardDataType == blackboardDataKeyGameDestroyMonsterKind.BlackboardDataType)
		{
			return MonsterKindType == blackboardDataKeyGameDestroyMonsterKind.MonsterKindType;
		}
		return false;
	}

	public override int GetHashCode()
	{
		return base.GetHashCode() ^ MonsterKindType.GetHashCode();
	}

	
}

public class BlackboardDataKeyTaskCompleteTimes : BlackboardDataKey
{
	public TaskType TaskType;
	public override string ParamsKey => TaskType.ToString();

	public BlackboardDataKeyTaskCompleteTimes()
		: base(BlackboardDataType.TaskCompleteTimes)
	{
	}

	public BlackboardDataKeyTaskCompleteTimes(TaskType type)
		: this()
	{
		TaskType = type;
	}

	public override bool Equals(object obj)
	{
		if (!(obj is BlackboardDataKeyTaskCompleteTimes blackboardDataKeyTaskCompleteTimes))
		{
			return false;
		}
		if (BlackboardDataType == blackboardDataKeyTaskCompleteTimes.BlackboardDataType)
		{
			return TaskType == blackboardDataKeyTaskCompleteTimes.TaskType;
		}
		return false;
	}

	public override int GetHashCode()
	{
		return base.GetHashCode() ^ TaskType.GetHashCode();
	}

	
}

public class BlackboardDataKeyGetItem : BlackboardDataKey
{
	public int ItemId;
	public SourceOperate? SourceOperate;
	public override string ParamsKey
	{
		get
		{
			if (!SourceOperate.HasValue)
			{
				return "ALL";
			}
			return SourceOperate.Value.ToString();
		}
	}

	public BlackboardDataKeyGetItem()
		: base(BlackboardDataType.GetItem)
	{
	}

	public BlackboardDataKeyGetItem(int itemId, SourceOperate? sourceOperate)
		: this()
	{
		ItemId = itemId;
		SourceOperate = sourceOperate;
	}

	public override bool Equals(object obj)
	{
		if (!(obj is BlackboardDataKeyGetItem blackboardDataKeyGetItem))
		{
			return false;
		}
		if (BlackboardDataType == blackboardDataKeyGetItem.BlackboardDataType && ItemId == blackboardDataKeyGetItem.ItemId)
		{
			return SourceOperate == blackboardDataKeyGetItem.SourceOperate;
		}
		return false;
	}

	public override int GetHashCode()
	{
		if (SourceOperate.HasValue)
		{
			return base.GetHashCode() ^ ItemId.GetHashCode() ^ SourceOperate.Value.GetHashCode();
		}
		return base.GetHashCode() ^ ItemId.GetHashCode();
	}

	

	
}

public abstract class TreasureDataBase {
        protected List<BlackboardDataKey> mBlackboardDataKeys;
        public BlackboardDataType BlackboardDataType;
        public WorldStageTypeForestInfoParser WorldStages;
    public virtual List<BlackboardDataKey> GetBlackboardDataKeys()
	{
		if (mBlackboardDataKeys == null)
		{
			InitBlackboardDataKey();
		}
		return mBlackboardDataKeys;
	}
protected virtual void InitBlackboardDataKey()
	{
		mBlackboardDataKeys = new List<BlackboardDataKey>
		{
			new BlackboardDataKey(BlackboardDataType)
		};
	}
public virtual long GetCurrentCount(ITreasureTaskPlayer player)
	{
		long num = 0L;
		foreach (BlackboardDataKey blackboardDataKey in GetBlackboardDataKeys())
		{
			num += player.GetBlackboardDataValue<long>(blackboardDataKey);
		}
		return num;
	}
}
public sealed class TreasureData : TreasureDataBase {

}
public sealed class TreasureDataEquipSplitTimes : TreasureDataBase {
public List<EquipPos> EquipPos;
public override List<BlackboardDataKey> GetBlackboardDataKeys()
	{
		List<BlackboardDataKey> list = new List<BlackboardDataKey>();
		foreach (EquipPos equipPo in EquipPos)
		{
			BlackboardDataKeyEquipSplitTimes item = new BlackboardDataKeyEquipSplitTimes(equipPo);
			list.Add(item);
		}
		return list;
	}
}
public sealed class TreasureDataEquipLevel : TreasureDataBase {
public List<EquipPos> EquipPos;
public override List<BlackboardDataKey> GetBlackboardDataKeys()
	{
		List<BlackboardDataKey> list = new List<BlackboardDataKey>();
		foreach (EquipPos equipPo in EquipPos)
		{
			BlackboardDataKeyEquipLevel item = new BlackboardDataKeyEquipLevel(equipPo);
			list.Add(item);
		}
		return list;
	}
}
public sealed class TreasureDataCostItem : TreasureDataBase {
public int ItemClassId;
public SourceOperate? SourceOperate;
protected override void InitBlackboardDataKey()
	{
		mBlackboardDataKeys = new List<BlackboardDataKey>
		{
			new BlackboardDataKeyCostItem(ItemClassId, SourceOperate)
		};
	}
}
public sealed class TreasureDataGameEndResult : TreasureDataBase {
public int MapClassId;
public bool IsWin;
protected override void InitBlackboardDataKey()
	{
		mBlackboardDataKeys = new List<BlackboardDataKey>
		{
			new BlackboardDataKeyGameEndResult(MapClassId, IsWin)
		};
	}
}
public sealed class TreasureDataBattleStatus : TreasureDataBase {
public BattleEventType TaskBattleType;
public int StatusId;
protected override void InitBlackboardDataKey()
	{
		mBlackboardDataKeys = new List<BlackboardDataKey>
		{
			new BlackboardDataKeyBattleStatus(TaskBattleType, StatusId)
		};
	}
}
public sealed class TreasureDataMapExploreData : TreasureDataBase {
public int MapClassId;
public List<MapEntityWorldStageType> MapEntityWorldStageTypes;
public bool SpawnOrEnd;
public override List<BlackboardDataKey> GetBlackboardDataKeys()
	{
		List<BlackboardDataKey> list = new List<BlackboardDataKey>();
		WorldStageTypeForestInfoParser worldStageTypeForestInfoParser = WorldStages;
		foreach (MapEntityWorldStageType mapEntityWorldStageType in MapEntityWorldStageTypes)
		{
			list.Add(new BlackboardDataKeyMapExploreData(MapClassId, -1, -1, mapEntityWorldStageType, SpawnOrEnd));
			HashSet<MapEntityWorldStageType> worldstageTypeChildren = worldStageTypeForestInfoParser.GetWorldstageTypeChildren(mapEntityWorldStageType);
			if (worldstageTypeChildren == null)
			{
				continue;
			}
			foreach (MapEntityWorldStageType item in worldstageTypeChildren)
			{
				list.Add(new BlackboardDataKeyMapExploreData(MapClassId, -1, -1, item, SpawnOrEnd));
			}
		}
		return list;
	}
}
public sealed class TreasureDataGameDestroyMonsterKind : TreasureDataBase {
public MapEntityWorldStageType MonsterKindType;
public override List<BlackboardDataKey> GetBlackboardDataKeys()
	{
		return new List<BlackboardDataKey>(1)
		{
			new BlackboardDataKeyGameDestroyMonsterKind(MonsterKindType)
		};
	}
}
public sealed class TreasureDataTaskCompleteTimes : TreasureDataBase {
public TaskType TaskType;
protected override void InitBlackboardDataKey()
	{
		mBlackboardDataKeys = new List<BlackboardDataKey>
		{
			new BlackboardDataKeyTaskCompleteTimes(TaskType)
		};
	}
}
public sealed class TreasureDataGetItem : TreasureDataBase {
public int ItemClassId;
public HashSet<SourceOperate> SourceOperates;
protected override void InitBlackboardDataKey()
	{
		List<BlackboardDataKey> list = new List<BlackboardDataKey>();
		if (SourceOperates == null)
		{
			list.Add(new BlackboardDataKeyGetItem(ItemClassId, null));
		}
		else
		{
			foreach (SourceOperate sourceOperate in SourceOperates)
			{
				list.Add(new BlackboardDataKeyGetItem(ItemClassId, sourceOperate));
			}
		}
		mBlackboardDataKeys = list;
	}
}
public sealed class WorldStageTypeForestInfo { public MapEntityWorldStageType WorldStageType, ParentType; }
    public sealed class WorldStageTypeForestInfoParser {
        private readonly Dictionary<MapEntityWorldStageType,WorldStageTypeForestInfo> configs;
        private readonly Dictionary<MapEntityWorldStageType,MapEntityWorldStageType> mWorldStageTypeParentDic = new Dictionary<MapEntityWorldStageType,MapEntityWorldStageType>();
        private readonly Dictionary<MapEntityWorldStageType,HashSet<MapEntityWorldStageType>> mWorldStageTypeChildrenSetDic = new Dictionary<MapEntityWorldStageType,HashSet<MapEntityWorldStageType>>();
        public WorldStageTypeForestInfoParser(IEnumerable<WorldStageTypeForestInfo> rows) {
            configs=new Dictionary<MapEntityWorldStageType,WorldStageTypeForestInfo>();
            foreach(var row in rows)configs.Add(row.WorldStageType,row); PostParse();
        }
    private void PostParse()
	{
		
		foreach (KeyValuePair<MapEntityWorldStageType, WorldStageTypeForestInfo> config in configs)
		{
			MapEntityWorldStageType parentType = config.Value.ParentType;
			mWorldStageTypeParentDic[config.Key] = parentType;
			if (parentType != MapEntityWorldStageType.None)
			{
				if (!mWorldStageTypeChildrenSetDic.TryGetValue(parentType, out var value))
				{
					HashSet<MapEntityWorldStageType> hashSet = (mWorldStageTypeChildrenSetDic[parentType] = new HashSet<MapEntityWorldStageType>());
					value = hashSet;
				}
				value.Add(config.Key);
			}
		}
	}
public HashSet<MapEntityWorldStageType> GetWorldstageTypeChildren(MapEntityWorldStageType parentType)
	{
		if (!mWorldStageTypeChildrenSetDic.TryGetValue(parentType, out var value))
		{
			return null;
		}
		return value;
	}
}
}
