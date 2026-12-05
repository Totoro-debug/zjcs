// Complete selected official source; platform state and services are explicit.
using Object = UnityEngine.Object;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.StorySourceFade;
using Zjcs.Official.StoryAnimation;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.CombatAppearance;
using Zjcs.Official.MapRootViews;
using MapRegionStatus = Zjcs.Official.MapRootViews.MapRegionStatus;
using Zjcs.Official.World.NativeTerrain.Common;
using MyContainer = Zjcs.Official.EntityContainers.MyContainer;
using System;
using System.Collections.Generic;
using UnityEngine;

namespace Zjcs.Official.MapCharacterViews
{
[System.Serializable]
public class ECWorldMapCharacterView : ECMapCharacterBaseView
{
	public static readonly int sMapCharacterStatusKeyHash = Animator.StringToHash("alive_status");

	private bool mIsUseClientStatus;

	private MyMapCharacterStatusType mMapCharacterClientStatus;

	private MeMapCharacterExtendSupport mMeMapCharacterExtendSupport;

	private List<IMapCharacter> mTeamMembers = new List<IMapCharacter>();

	public IMapCharacterRootContext MapRootManagerProxy { get; set; }

	protected override void Load()
	{
		mOnFadeCompletedAction = OnFadeCompleted;
		base.Load();
		if (MapCharacter?.Character?.PlayerId == MapMyCharacterManager.Context.MainPlayerId)
		{
			LoadMeSupport();
		}
		InitTeamMemberItem();
		if ((bool)mData.PlayerAppearance)
		{
			PlayerAnimatorAppearance playerAppearance = mData.PlayerAppearance;
			playerAppearance.OnAnimatorChanged = (Action)Delegate.Combine(playerAppearance.OnAnimatorChanged, new Action(MapCharacter_OnAnimatorChanged));
		}
		MapCharacter.OnPlayerStatusUpdate += MapCharacter_OnPlayerStatusUpdate;
		MapMyCharacterManager.Context.TeamUpdated += InitTeamMemberItem;
		RefreshPlayerStatus();
		NotifyTeamMemberStatusUpdate();
	}

	protected override void Unload()
	{
		UnloadMeSupport();
		if (MapCharacter != null)
		{
			MapCharacter.OnPlayerStatusUpdate -= MapCharacter_OnPlayerStatusUpdate;
		}
		if ((bool)mData.PlayerAppearance)
		{
			PlayerAnimatorAppearance playerAppearance = mData.PlayerAppearance;
			playerAppearance.OnAnimatorChanged = (Action)Delegate.Remove(playerAppearance.OnAnimatorChanged, new Action(MapCharacter_OnAnimatorChanged));
		}
		MapMyCharacterManager.Context.TeamUpdated -= InitTeamMemberItem;
		base.Unload();
	}

	public void PlayerAppearanceInit(long playerId, bool forceUpdateInfo = false, Action onComplete = null)
	{
		mData.PlayerAppearance.Init(playerId, forceUpdateInfo, onComplete);
	}

	private void InitTeamMemberItem()
	{
		if (MapCharacter != null)
		{
			mData.SetTeamLeaderGoActive(MapMyCharacterManager.Context.TeamLeaderId == MapCharacter.Character.PlayerId);
		}
	}

	private void MapCharacter_OnAnimatorChanged()
	{
		RefreshPlayerStatus();
	}

	private void MapCharacter_OnPlayerStatusUpdate(PlayerStatus preStatus, PlayerStatus status)
	{
		RefreshPlayerStatus();
		NotifyTeamMemberStatusUpdate();
	}

	public override MyMapCharacterStatusType GetStatusType()
	{
		if (!mIsUseClientStatus)
		{
			return mMyMapCharacterStatusType;
		}
		return mMapCharacterClientStatus;
	}

	public override void StartOnlyClientMove(MyMapCharacterStatusType type)
	{
		mIsUseClientStatus = true;
		mMapCharacterClientStatus = type;
	}

	public override void EndOnlyClientMove()
	{
		mIsUseClientStatus = false;
	}

	private void NotifyTeamMemberStatusUpdate()
	{
		if (MapCharacter == null || !MapCharacter.TryGetTeamAllMembers(ref mTeamMembers) || mTeamMembers.Count <= 1)
		{
			return;
		}
		MyEntity myEntity = MyEntity;
		if ((Object)(object)myEntity == (Object)null)
		{
			return;
		}
		MyContainer myContainer = (MyContainer)myEntity.myContainer;
		if ((Object)(object)myContainer == (Object)null)
		{
			return;
		}
		foreach (IMapCharacter mTeamMember in mTeamMembers)
		{
			if (mTeamMember.Character.PlayerId != MapCharacter.Character.PlayerId)
			{
				MyEntity entity = myContainer.GetEntity(mTeamMember.Entity.Id);
				if (!((Object)(object)entity == (Object)null))
				{
					entity.GetECView<ECMapCharacterBaseView>()?.TeamMemberPlayerStatusUpdate();
				}
			}
		}
	}

	public override void TeamMemberPlayerStatusUpdate()
	{
		RefreshPlayerStatus();
	}

	private void RefreshPlayerStatus()
	{
		PlayerStatus playerStatus = MapCharacter.PlayerStatus;
		PlayerStatus meTeamStatus = MapCharacter.GetMeTeamStatus();
		mMyMapCharacterStatusType = GetMyStatusType(playerStatus, meTeamStatus);
		mData.AnimationControllerSetFloat(((Object)mOwner).GetInstanceID(), sMapCharacterStatusKeyHash, (float)mMyMapCharacterStatusType, isEndResume: false);
	}

	private MyMapCharacterStatusType GetMyStatusType(PlayerStatus meStatus, PlayerStatus teamStatus)
	{
		return teamStatus switch
		{
			PlayerStatus.Die => meStatus switch
			{
				PlayerStatus.Normal => MyMapCharacterStatusType.Walk,
				PlayerStatus.Die => MyMapCharacterStatusType.Die,
				_ => MyMapCharacterStatusType.Die,
			},
			PlayerStatus.Normal => MyMapCharacterStatusType.Normal,
			_ => MyMapCharacterStatusType.Normal,
		};
	}

	private void OnFadeCompleted()
	{
		if (mGridOverlaySupporter.IsShow)
		{
			RefreshPlayerStatus();
		}
	}

	private void LoadMeSupport()
	{
		MeMapCharacterExtendSupport meMapCharacterExtendSupportPrefab = MapRootManagerProxy.GetEcView<ECMapCharacterSpawnerView>().MeMapCharacterExtendSupportPrefab;
		mMeMapCharacterExtendSupport = MapRootManagerProxy.Instantiate(meMapCharacterExtendSupportPrefab, mData.MeSupportSlot, false);
	}

	private void UnloadMeSupport()
	{
		if (!((Object)(object)mMeMapCharacterExtendSupport == (Object)null))
		{
			Object.Destroy((Object)(object)((Component)mMeMapCharacterExtendSupport).gameObject);
			mMeMapCharacterExtendSupport = null;
		}
	}

	public CharacterRegionLightHandler GetCharacterRegionLightHandler()
	{
		if ((Object)(object)mMeMapCharacterExtendSupport != (Object)null)
		{
			return mMeMapCharacterExtendSupport.RegionLightHandler;
		}
		return null;
	}
}
}
