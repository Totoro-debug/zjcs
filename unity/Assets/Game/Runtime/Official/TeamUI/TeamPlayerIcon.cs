// Complete current original class; see player-icon-self source receipt.
using UnityEngine;
using Object=UnityEngine.Object;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
namespace Zjcs.Official.TeamUI
{
public class TeamPlayerIcon : UIBase
{
	public PlayerIconMe myIconMe;

	public TeamPlayerIconOther myIconOther;

	[SerializeField]
	private WorldStateSwitcher<bool> mIsSelfSwitcher;

	private IProfessionInfoTarget mTargetData;

    private ITeamIconServices services;
    private ITeamIconDetailServices DetailServices => services as ITeamIconDetailServices ??
        throw new System.InvalidOperationException("Bind the original player-target factory.");
    public void Configure(ITeamIconServices value)
    {
        services=value??throw new System.ArgumentNullException(nameof(value));
        if(myIconMe){myIconMe.ConfigureInfo(value.PlayerInfo);if(myIconMe.InfoUI)myIconMe.InfoUI.ConfigureInfo(value.PlayerInfo);}
        if(myIconOther)myIconOther.Configure(value);
    }

	public bool InitFinished
	{
		get
		{
			if (!((Object)(object)myIconMe != (Object)null) || !myIconMe.InitFinished)
			{
				if ((Object)(object)myIconOther != (Object)null)
				{
					return myIconOther.InitFinished;
				}
				return false;
			}
			return true;
		}
	}

	public IProfessionInfoTarget TargetData => mTargetData;

	public bool IsSelfPlayer
	{
		get
		{
			if ((mTargetData.TargetType == ActorTargetType.Player))
			{
				return mTargetData.TargetId == services.MainPlayerId;
			}
			return false;
		}
	}

	private void Reset()
	{
		myIconMe = ((Component)this).GetComponent<PlayerIconMe>();
		myIconOther = ((Component)this).GetComponent<TeamPlayerIconOther>();
	}

	public void Init(IProfessionInfoTarget data, bool keepUpdate = false, bool forceShowStatus = false, object playerLiteInfo = null, bool isNameWithPlanesName = false, int skillPlanRef = 0, int equipPlanRef = 0, int treasurePlanRef = 0, int skillPlanGroupId = 0)
	{
		InitWrapper(() =>
		{
			mTargetData = data;
			bool isSelfPlayer = IsSelfPlayer;
			if ((Object)(object)myIconMe != (Object)null)
			{
				((Behaviour)myIconMe).enabled = isSelfPlayer;
			}
			if ((Object)(object)myIconOther != (Object)null)
			{
				((Behaviour)myIconOther).enabled = !isSelfPlayer;
			}
			if (isSelfPlayer)
			{
				myIconMe.Init(playerLiteInfo, mTargetData, isNameWithPlanesName);
				myIconMe.SetBattlePlanRefs(skillPlanRef, equipPlanRef, treasurePlanRef, skillPlanGroupId);
			}
			else
			{
				myIconOther.Init(mTargetData, keepUpdate, forceShowStatus, playerLiteInfo, isNameWithPlanesName);
				myIconOther.SetBattlePlanRefs(skillPlanRef, equipPlanRef, treasurePlanRef, skillPlanGroupId);
			}
			mIsSelfSwitcher.SetState(isSelfPlayer);
		});
	}

	public void Init(long playerId, bool keepUpdate = false, bool forceShowStatus = false, object playerLiteInfo = null, bool isNameWithPlanesName = false)
	{
		Init(DetailServices.CreatePlayerTarget(playerId), keepUpdate, forceShowStatus, playerLiteInfo, isNameWithPlanesName);
	}

	public override void ResetInitState()
	{
		base.ResetInitState();
		if ((Object)(object)myIconMe != (Object)null)
		{
			myIconMe.ResetInitState();
		}
		if ((Object)(object)myIconOther != (Object)null)
		{
			myIconOther.ResetInitState();
		}
	}

	public PlayerInfoData GetPlayerInfoData()
	{
		if (IsSelfPlayer)
		{
			return myIconMe.InfoUI.PlayerInfoData;
		}
		return myIconOther.InfoUI.PlayerInfoData;
	}

	public PlayerInfoUI GetPlayerInfoUI()
	{
		if (IsSelfPlayer)
		{
			return myIconMe.InfoUI;
		}
		return myIconOther.InfoUI;
	}

	public void SetShowCollectionImg(bool isShow)
	{
		if ((Object)(object)myIconMe != (Object)null && (Object)(object)myIconMe.InfoUI != (Object)null)
		{
			myIconMe.InfoUI.SetShowCollectionImg(isShow);
		}
		if ((Object)(object)myIconOther != (Object)null && (Object)(object)myIconOther.InfoUI != (Object)null)
		{
			myIconOther.InfoUI.SetShowCollectionImg(isShow);
		}
	}

	public void SetNameTextActive(bool isActive)
	{
		if (IsSelfPlayer)
		{
			myIconMe.SetNameTextActive(isActive);
		}
		else
		{
			myIconOther.SetNameTextActive(isActive);
		}
	}

	public void SetStatus(int status)
	{
		if (IsSelfPlayer)
		{
			myIconMe.SetStatus(status);
		}
		else
		{
			myIconOther.SetStatus(status);
		}
	}
}

}
