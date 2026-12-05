// Complete current original class; see current-chat-tips receipt.
namespace Zjcs.Official.ChatTips
{
using Object=UnityEngine.Object;
using IWindowOperator=Zjcs.Official.ProfessionUI.IWindowOperator;
using UITouchPass=Zjcs.Official.PartnersUI.UITouchPass;
using ChatInfo=Zjcs.Official.ChatTips.IChatInfo;
using ChatContentDataDialog=Zjcs.Official.ChatTips.IChatContentDataDialog;
using ChatContentDataEmoji=Zjcs.Official.ChatTips.IChatContentDataEmoji;
using ChatContentDataSystem=Zjcs.Official.ChatTips.IChatContentDataSystem;
using ChatContentDataSendRedPacket=Zjcs.Official.ChatTips.IChatContentDataSendRedPacket;
using ChatHyperLinkData=Zjcs.Official.ChatTips.IChatHyperLinkData;
using SystemMsgDetailDataStrategy=Zjcs.Official.ChatTips.IChatSystemDetailStrategy;
using ChatSystemMsgRuleInfo=Zjcs.Official.ChatTips.IChatSystemRule;
using AutoAlignForSingleMultiLineText=Zjcs.Official.WorldUI.WorldAutoAlignForSingleMultiLineText;
using Zjcs.Official.UiTips;
using Zjcs.Official.ChatEmoji;
using Zjcs.Official.WorldToUI;

public enum ChatSystemMsgRuleType
{
	None,
	AchieveLevel,
	ChangeSkill,
	TeamEnter,
	TeamLeave,
	TeamKick,
	TeamDismiss,
	TeamPromoteLeader,
	TeamTargetUpdate,
	TeamEnterForNpc,
	LegionWelcomeMember,
	LegionMemberKicked,
	LegionMemberQuit,
	LegionCreate,
	LegionUpdatePermissions,
	LegionMapHangUpAffairOpen,
	LegionMapHangUpAffairBoostOpen,
	LegionMapHangUpAffairOpenSkillStudy,
	LegionMapHangUpAffairCompleteBuildingBuild,
	LegionMapHangUpAffairCompleteBuildingUpgrade,
	LegionMapHangUpAffairCompleteSkillStudy,
	ShareInteraction,
	RoomEnter,
	RoomLeave,
	RoomKick,
	RoomDismiss,
	RoomPromoteLeader,
	RoomTargetUpdate,
	RedPackedtClaimed,
	ActivityBroadcast,
	RoleTraded
}
}
