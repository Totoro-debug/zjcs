// Complete current original class; see player-bubble-handlers receipt.
namespace Zjcs.Official.PlayerBubbles
{
using Object=UnityEngine.Object;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityClientComponents;
using IEventReceiver=Zjcs.Official.World.Map13EntityEvents.IEventReceiver;
using SceneType=Zjcs.Official.HomeCamera.SceneType;
using SceneData=Zjcs.Official.PlayerBubbles.IPlayerBubbleSceneData;
using CharacterLiteStatusInfo=Zjcs.Official.PlayerBubbles.IPlayerBubbleLiteStatusInfo;
using PlayerBehaviourStatusData=Zjcs.Official.PlayerBubbles.IPlayerBubbleBehaviourData;
using PlayerChatStatusData=Zjcs.Official.PlayerBubbles.IPlayerBubbleChatStatusData;
using PlayerBehaviourStatusInfo=Zjcs.Official.PlayerBubbles.IPlayerBubbleBehaviourRule;
using System;
using System.Collections.Generic;
using System.Linq;

public class PlayerBubbleHandlerBehaviour : PlayerBubbleHandler
{
	public List<PlayerBehaviourStatus> StatusListenLIst;

	private Dictionary<PlayerBehaviourStatus, PlayerBubbleBehaviour> mBubbleDict = new Dictionary<PlayerBehaviourStatus, PlayerBubbleBehaviour>();

	private List<PlayerBehaviourStatus> mPlayerStatus = new List<PlayerBehaviourStatus>();

	private IDisposable mLiteStatusInfoSubscriptionDisposable;

	private const PlayerBubblePriority kPriority = PlayerBubblePriority.Low;

    private IPlayerBubbleLiteStatusInfoManager CharacterLiteStatusInfoManager { get; set; }
    private IPlayerBubbleStatusRules StatusRules { get; set; }
    public void ConfigureStatus(IPlayerBubbleLiteStatusInfoManager statuses,IPlayerBubbleStatusRules rules)
    {
        if(gameObject.activeInHierarchy)throw new InvalidOperationException("Bind the inactive original status handler.");
        CharacterLiteStatusInfoManager=statuses??throw new ArgumentNullException(nameof(statuses));
        StatusRules=rules??throw new ArgumentNullException(nameof(rules));
    }

	private void OnLiteStatusRefresh(CharacterLiteStatusInfo info)
	{
		List<PlayerBehaviourStatus> list = CalcValidStatus(info.BehaviourStatusDict);
		IEnumerable<PlayerBehaviourStatus> enumerable = list.Except(mPlayerStatus);
		IEnumerable<PlayerBehaviourStatus> enumerable2 = mPlayerStatus.Except(list);
		foreach (PlayerBehaviourStatus item in enumerable)
		{
			OnPlayerBehaviourStatusAdd(info.BehaviourStatusDict[item]);
		}
		foreach (PlayerBehaviourStatus item2 in enumerable2)
		{
			OnPlayerBehaviourStatusRemove(item2);
		}
		mPlayerStatus = list;
	}

	private void DoSubscribe()
	{
		if (mLiteStatusInfoSubscriptionDisposable == null && mPlayerId != 0L && !RobotState.IsRobot)
		{
			mLiteStatusInfoSubscriptionDisposable = CharacterLiteStatusInfoManager.Subscribe(mPlayerId, OnLiteStatusRefresh);
		}
	}

	private void DoUnsubscribe()
	{
		mLiteStatusInfoSubscriptionDisposable?.Dispose();
		mLiteStatusInfoSubscriptionDisposable = null;
	}

	protected void RemoveAllBubble(bool instant = false)
	{
		foreach (PlayerBubbleBehaviour item in mBubbleDict.Values.ToList())
		{
			BubbleController.StopBubble(item, instant);
		}
		mPlayerStatus.Clear();
	}

	protected virtual void OnPlayerBehaviourStatusAdd(PlayerBehaviourStatusData data)
	{
		if (Active && StatusListenLIst.Contains(data.Status))
		{
			TryCreateBubble(data);
		}
	}

	protected virtual void OnPlayerBehaviourStatusRemove(PlayerBehaviourStatus status)
	{
		if (Active && mBubbleDict.TryGetValue(status, out var value))
		{
			BubbleController.StopBubble(value);
		}
	}

	protected override void OnActiveChanged()
	{
		if (Active)
		{
			DoSubscribe();
			return;
		}
		DoUnsubscribe();
		RemoveAllBubble(instant: true);
	}

	protected void TryCreateBubble(PlayerBehaviourStatusData data)
	{
		PlayerBehaviourStatusInfo playerBehaviourStatusInfo = StatusRules.Behaviour(data.Status);
		if (BubbleController.CanPlayBubble(PlayerBubblePriority.Low, playerBehaviourStatusInfo.Trigger))
		{
			if (mBubbleDict.TryGetValue(data.Status, out var value))
			{
				BubbleController.StopBubble(value, instant: true);
			}
			PlayerBubbleBehaviour bubble = GetBubble<PlayerBubbleBehaviour>(PlayerBubbleType.Behaviour, PlayerBubblePriority.Low, playerBehaviourStatusInfo.Trigger);
			bubble.SetData(data);
			mBubbleDict[data.Status] = bubble;
			BubbleController.PlayBubble(bubble);
		}
	}

	protected override void OnBubbleStop(PlayerBubbleBase bubble)
	{
		base.OnBubbleStop(bubble);
		if (bubble is PlayerBubbleBehaviour playerBubbleBehaviour)
		{
			mBubbleDict.Remove(playerBubbleBehaviour.Status);
		}
	}

	private List<PlayerBehaviourStatus> CalcValidStatus(Dictionary<PlayerBehaviourStatus, PlayerBehaviourStatusData> dict)
	{
		if (dict == null || !dict.TryGetValue(PlayerBehaviourStatus.Chat, out var value))
		{
			return dict?.Keys?.ToList() ?? new List<PlayerBehaviourStatus>();
		}
		List<PlayerBehaviourStatus> list = dict.Keys.ToList();
		PlayerChatStatusData playerChatStatusData = value as PlayerChatStatusData;
		if (!StatusRules.ChatChannel(playerChatStatusData.ChannelType).ShowBubble)
		{
			list.Remove(PlayerBehaviourStatus.Chat);
			return list;
		}
		if (!HandlerSession.MainPlayer.ContainChannel(playerChatStatusData.ChannelType, playerChatStatusData.ChannelId) && !playerChatStatusData.IsSameChannel(ChatChannelType.Private, HandlerSession.MainPlayer.Id))
		{
			list.Remove(PlayerBehaviourStatus.Chat);
			return list;
		}
		return list;
	}
}
}
