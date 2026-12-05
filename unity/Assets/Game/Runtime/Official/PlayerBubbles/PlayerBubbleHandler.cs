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
using UnityEngine;

public abstract class PlayerBubbleHandler : MonoBehaviour, IMyEntityStartEventReceiver, IEventReceiver, IMyEntityRemoveEventReceiver
{
	[SerializeField]
	private SceneType mActiveSceneType;

	protected SceneType mCurSceneType;

	protected PlayerBubbleController BubbleController;

	protected long mPlayerId;

	protected MyCharacter mMyCharacter;

	protected MyEntity mEntityComp;

	protected bool mActive;

	protected bool mIsInit;

	protected bool Active
	{
		get
		{
			return mActive;
		}
		set
		{
			if (mActive != value)
			{
				mActive = value;
				OnActiveChanged();
			}
		}
	}

    protected IPlayerBubbleSceneManager SceneManager { get; private set; }
    protected IPlayerBubbleRobotState RobotState { get; private set; }
    protected IPlayerBubbleHandlerSession HandlerSession { get; private set; }
    public void Configure(IPlayerBubbleSceneManager scenes,IPlayerBubbleRobotState robot,IPlayerBubbleHandlerSession session)
    {
        if(gameObject.activeInHierarchy)throw new InvalidOperationException("Bind the inactive original bubble handler before Awake.");
        SceneManager=scenes??throw new ArgumentNullException(nameof(scenes));
        RobotState=robot??throw new ArgumentNullException(nameof(robot));
        HandlerSession=session??throw new ArgumentNullException(nameof(session));
    }

	private void Awake()
	{
		BubbleController = ((Component)this).GetComponentInParent<PlayerBubbleController>();
		mEntityComp = ((Component)this).GetComponentInParent<MyEntity>();
		mEntityComp.StartEvent += (IMyEntityStartEventReceiver)this;
		mEntityComp.RemoveEvent += (IMyEntityRemoveEventReceiver)this;
		SceneManager.OnPreLoadScene += new Action<SceneData>(OnPreLoadScene);
		SceneManager.OnActiveScenePostUpdate += new Action<SceneData, SceneData>(OnPostEnterScene);
	}

	private void OnDestroy()
	{
		BubbleController = null;
		if (mEntityComp)
		{
			mEntityComp.StartEvent -= (IMyEntityStartEventReceiver)this;
			mEntityComp.RemoveEvent -= (IMyEntityRemoveEventReceiver)this;
		}
		if (SceneManager != null)
		{
			SceneManager.OnPreLoadScene -= new Action<SceneData>(OnPreLoadScene);
			SceneManager.OnActiveScenePostUpdate -= new Action<SceneData, SceneData>(OnPostEnterScene);
		}
	}

	public virtual void MyEntity_OnStart(MyEntity myEntity, bool newEntity)
	{
		mMyCharacter = ((Component)mEntityComp).GetComponent<MyCharacter>();
		mPlayerId = mMyCharacter.Component.PlayerId;
		RobotState.OnPlayerRobotStateUpdate += OnPlayerRobotStateUpdate;
		mIsInit = true;
		mCurSceneType = SceneManager.ActiveScene.SceneType;
		RefreshActiveStatus();
	}

	public virtual void MyEntity_OnRemove(MyEntity entity)
	{
		Active = false;
		mIsInit = false;
		RobotState.OnPlayerRobotStateUpdate -= OnPlayerRobotStateUpdate;
		mMyCharacter = null;
		mPlayerId = 0L;
	}

	private void OnPreLoadScene(SceneData to)
	{
		mCurSceneType = to.SceneType;
		RefreshActiveStatus();
	}

	protected void OnPostEnterScene(SceneData from, SceneData to)
	{
		mCurSceneType = to.SceneType;
		RefreshActiveStatus();
	}

	protected void OnPlayerRobotStateUpdate(bool isRobot)
	{
		RefreshActiveStatus();
	}

	private void RefreshActiveStatus()
	{
		bool flag = HandlerSession.HasMeManager && HandlerSession.IsGamePlayback;
		Active = mIsInit && mActiveSceneType == mCurSceneType && !RobotState.IsRobot && !flag;
	}

	protected abstract void OnActiveChanged();

	protected T GetBubble<T>(PlayerBubbleType bubbleType, PlayerBubblePriority priority, bool trigger) where T : PlayerBubbleBase
	{
		T bubble = PlayerBubbleManager.Instace.GetBubble<T>(bubbleType);
		bubble.Init(bubbleType, priority, trigger, ((Component)this).gameObject);
		bubble.OnStop += OnBubbleStop;
		return bubble;
	}

	protected virtual void OnBubbleStop(PlayerBubbleBase bubble)
	{
		RecycleBubble(bubble);
	}

	protected void RecycleBubble(PlayerBubbleBase bubble)
	{
		bubble.OnStop -= OnBubbleStop;
		if ((Object)(object)PlayerBubbleManager.Instace != (Object)null)
		{
			PlayerBubbleManager.Instace.RecycleBubble(bubble);
		}
	}
}
}
