// Complete current original PlayerIconOther; see its source receipt.
using System;
using System.Collections.Generic;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Object=UnityEngine.Object;
namespace Zjcs.Official.TeamUI
{
public class TeamPlayerIconOther : UIBase
{
	private const float kRequestLoopInterval = 9f;

	public Component myIconStatus;

	public bool myKeepUpdate;

	public bool myForceShowStatus;

	public PlayerInfoUI InfoUI;

	public bool ShowInfoOnClick = true;

	public bool IsShowNpcInfo = true;

	[SerializeField]
	private int mPanelPopupSceneType = 4;

	public PlayerInfoData mInfoData;

	private IProfessionInfoTarget mTargetData;

	private CancellationTokenSource mCancellationTokenDisposable;

	private bool mDataInited;

	private List<long> mPlayerIDs;

	private object mPlayerLiteInfo;

	private Action<object> mOnLiteInfoUpdated;

	private int mSkillPlanRef;

	private int mEquipPlanRef;

	private int mTreasurePlanRef;

	private int mSkillPlanGroupId;

    private ITeamIconServices services;
    private ITeamIconStatus Status => (ITeamIconStatus)myIconStatus;
    private ITeamIconDetailServices DetailServices => services as ITeamIconDetailServices ??
        throw new InvalidOperationException("Bind the original target factory and explicit player battle-plan detail services.");
    public void Configure(ITeamIconServices value)
    { services=value??throw new ArgumentNullException(nameof(value));if(InfoUI)InfoUI.ConfigureInfo(value.PlayerInfo); }

	public string Name => mInfoData.Name;

	private long PlayerId
	{
		get
		{
			if (!(mTargetData.TargetType == ActorTargetType.Player))
			{
				return 0L;
			}
			return mTargetData.TargetId;
		}
	}

	private List<long> PlayerIDs
	{
		get
		{
			if (mPlayerIDs == null)
			{
				mPlayerIDs = new List<long>();
			}
			return mPlayerIDs;
		}
	}

	public bool InitFinished
	{
		get
		{
			if (mDataInited)
			{
				if (!((Object)(object)myIconStatus == (Object)null) && Status.IsVisible)
				{
					return Status.InitFinished;
				}
				return true;
			}
			return false;
		}
	}

	public void SetBattlePlanRefs(int skillPlanRef, int equipPlanRef, int treasurePlanRef, int skillPlanGroupId)
	{
		mSkillPlanRef = skillPlanRef;
		mEquipPlanRef = equipPlanRef;
		mTreasurePlanRef = treasurePlanRef;
		mSkillPlanGroupId = skillPlanGroupId;
	}

	private void Reset()
	{
		myIconStatus = ((Component)this).GetComponent<ITeamIconStatus>() as Component;
		InfoUI = ((Component)this).GetComponent<PlayerInfoUI>();
	}

	public void Init(IProfessionInfoTarget data, bool keepUpdate = false, bool forceShowStatus = false, object playerLiteInfo = null, bool isNameWithPlanesName = false, Action<object> onLiteInfoUpdated = null)
	{
		InitWrapper(() =>
		{
			mPlayerLiteInfo = playerLiteInfo;
			mOnLiteInfoUpdated = onLiteInfoUpdated;
			mTargetData = data;
			myKeepUpdate = keepUpdate;
			myForceShowStatus = forceShowStatus;
			if ((Object)(object)myIconStatus != (Object)null)
			{
				Status.Init(data);
				UpdateIconStatus();
			}
			InfoUI.IsNameWithPlanesName = isNameWithPlanesName;
		});
	}

	public void Init(long playerId, bool keepUpdate = false, bool forceShowStatus = false, object playerLiteInfo = null, Action<object> onLiteInfoUpdated = null)
	{
		Init(DetailServices.CreatePlayerTarget(playerId), keepUpdate, forceShowStatus, playerLiteInfo, isNameWithPlanesName: false, onLiteInfoUpdated);
	}

	public override void ResetInitState()
	{
		if ((Object)(object)InfoUI != (Object)null && (Object)(object)InfoUI.PlayerHeadPortrait != (Object)null)
		{
			((IProfessionPlayerInfoHead)InfoUI.PlayerHeadPortrait).ResetInitState();
		}
		base.ResetInitState();
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		if (mPlayerLiteInfo == null)
		{
			mCancellationTokenDisposable = new CancellationTokenSource();
			UniTaskVoid val = RequestPlayerLiteInfo(mCancellationTokenDisposable.Token);
			val.Forget();
		}
		else
		{
			InitByInfo(mPlayerLiteInfo);
		}
		if (!((Object)(object)myIconStatus != (Object)null))
		{
			return;
		}
		UpdateIconStatus();
		if (!services.MainPlayerAvailable)
		{
			Debug.LogError("PlayerIconOther OnEnableAndInited !services.MainPlayerAvailable", this);
		}
		if ((mTargetData.TargetType == ActorTargetType.Player))
		{
			services.RelationAdded += RelationshipData_OnAddRelation;
			services.RelationRemoved += RelationshipData_OnRemoveRelation;
		}
	}

	protected override void OnDisableAndInited()
	{
		mDataInited = false;
		mSkillPlanRef = 0;
		mEquipPlanRef = 0;
		mTreasurePlanRef = 0;
		mSkillPlanGroupId = 0;
		Clear();
		if ((Object)(object)myIconStatus != (Object)null && (mTargetData.TargetType == ActorTargetType.Player) && services.RelationshipAvailable)
		{
			services.RelationAdded -= RelationshipData_OnAddRelation;
			services.RelationRemoved -= RelationshipData_OnRemoveRelation;
		}
		base.OnDisableAndInited();
	}

    private async UniTaskVoid RequestPlayerLiteInfo(CancellationToken cancellationToken)
    {
        object result=await services.GetLiteInfo(mTargetData,cancellationToken);
        InitByInfo(result);
        if(!myKeepUpdate){Clear();return;}
        while(!cancellationToken.IsCancellationRequested)
        {
            await UniTask.WaitForSeconds(kRequestLoopInterval,false,(PlayerLoopTiming)8,cancellationToken,false);
            result=await services.GetLiteInfo(mTargetData,cancellationToken,latest:true);
            InitByInfo(result);
        }
    }

	private void Clear()
	{
		CancellationTokenSource val = mCancellationTokenDisposable;
		if (val != null)
		{
			val.Cancel();
            val.Dispose();
		}
		mCancellationTokenDisposable = null;
	}

	public void InitByInfo(object info)
	{

		if (info == null)
		{
			Debug.LogWarning("PlayerIconOther 接受到空的信息, 玩家ID ", this);
			return;
		}
		if (services.LiteInfoId(info) != mTargetData.TargetId)
		{
			Debug.LogWarning("PlayerIconOther 接受到错误的信息, 玩家ID ", this);
		}
		mInfoData = services.PlayerInfo.BuildLiteData(info, mTargetData);
		InfoUI.Init(mInfoData, HandleOnClick);
		InfoUI.Refresh();
		mDataInited = true;
		mOnLiteInfoUpdated?.Invoke(info);
	}

	public void SetStatus(int status)
	{
	}

	public void HandleOnClick()
	{
		if (InitFinished && ShowInfoOnClick && (!mTargetData.IsNpc || IsShowNpcInfo))
		{
			ShowPlayerBaseInfo();
		}
	}

	public void SetNameTextActive(bool isActive)
	{
		InfoUI.SetNameTextActive(isActive);
	}

	private void ShowPlayerBaseInfo()
	{
		if (!mDataInited)
		{
			Debug.LogError("PlayerIconOther HandleOnClick PlayerInfo is not ready, player:", this);
		}
		ActorTargetType targetType = mTargetData.TargetType;
		if (targetType != ActorTargetType.Player && targetType == ActorTargetType.Npc)
		{
            services.PopupNpc(this,mTargetData as IProfessionInfoNpcTarget);
		}
		else
		{
			UniTaskVoid val = ShowPlayerInfo();
			val.Forget();
		}
	}

    private async UniTaskVoid ShowPlayerInfo()
    {
        if(mTargetData.TargetType!=ActorTargetType.Player)throw new InvalidCastException("Original detail request requires a PlayerTargetData.");
        long playerId=mTargetData.TargetId;
        object info=(mEquipPlanRef>0||mTreasurePlanRef>0)
            ? await DetailServices.GetPlayerBriefInfo(playerId,mEquipPlanRef,mTreasurePlanRef)
            : await services.GetPlayerBriefInfo(playerId);
        if(info!=null && gameObject!=null && gameObject.activeInHierarchy)
        {
            int explicitSkillPlanIndex=mSkillPlanRef>0?mSkillPlanRef-1:-1;
            int skillPlanGroupId=mSkillPlanGroupId>0?mSkillPlanGroupId:services.PlayerInfo.DuelSkillGroup(-1L,-1L);
            if(explicitSkillPlanIndex==-1)services.PopupPlayer(this,info,mPanelPopupSceneType,skillPlanGroupId);
            else DetailServices.PopupPlayer(this,info,mPanelPopupSceneType,skillPlanGroupId,explicitSkillPlanIndex);
        }
    }

	private void RelationshipData_OnRemoveRelation(long targetId)
	{
		if (PlayerId == targetId)
		{
			UpdateIconStatus();
		}
	}

	private void RelationshipData_OnAddRelation(long targetId)
	{
		if (targetId == PlayerId)
		{
			UpdateIconStatus();
		}
	}

	private void UpdateIconStatus()
	{
		if (myForceShowStatus || services.IsFriend(PlayerId))
		{
			((Behaviour)myIconStatus).enabled = true;
		}
		else
		{
			((Behaviour)myIconStatus).enabled = false;
			Status.UpdateFriendshipStatus();
		}
		Status.SetFriendInfo(((Behaviour)myIconStatus).enabled);
	}

	public GameObject GetModelGo()
	{
		return InfoUI.GetModelGo();
	}
}

}
