// Migrated complete selected official class; consumed state/services use explicit host boundaries.
using Object = UnityEngine.Object;
using Zjcs.Official.EntityViews;
using Zjcs.Official.StoryPlayables;
using IMyEntityStartEventReceiver = Zjcs.Official.EntityLifecycle.IMyEntityStartEventReceiver;
using IMyEntityRemoveEventReceiver = Zjcs.Official.EntityLifecycle.IMyEntityRemoveEventReceiver;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityContainers;
using MyContainer = Zjcs.Official.EntityContainers.MyContainer;
using Zjcs.Official.EntityWorldInput;
using Zjcs.Official.HomeSceneInput;
using Zjcs.Official.HomeMainUiControls;
using Zjcs.Official.MapRootVisibility;
using Zjcs.Official.MapRootFog;
using Zjcs.Official.World.NativeTerrain.Common;
using System;
using System.Collections.Generic;
using UnityEngine;


namespace Zjcs.Official.MapRootViews
{
public class ECGridVisibilityAgentView : ECViewBase
{
	[SerializeField]
	private CloudController2 mCloudController;

	private FogVisibilityAgentData mGridVisibilityAgent;

	private FogGroundData mGridGroundComponent;

	private MyContainer mContainer;

	private Pos2d? mUnlockCellSrcPosOverridePos;

	private bool mBanCloudControllerReveal;

	private List<Pos2d> mBanCloudPosList = new List<Pos2d>();

	public IMapRootViewContext MapRootManagerProxy { get; set; }

	public IFogVisibilityPlayer Player { get; set; }

	public FogVisibilityAgentData GridVisibility => mGridVisibilityAgent;

	public CloudController2 CloudController => mCloudController;

	public event Action<Pos2d, bool, bool> OnPosVisibilityUpdate;

	protected override void Load()
	{
		base.Load();
		mGridVisibilityAgent = GetComponent<FogVisibilityAgentData>();
		if (mGridVisibilityAgent == null)
		{
			UnityEngine.Debug.LogError("Official playable diagnostic");
			return;
		}
		mGridGroundComponent = mGridVisibilityAgent.GetComponent<FogGroundData>();
		if (mGridGroundComponent == null)
		{
			UnityEngine.Debug.LogError("Official playable diagnostic");
			return;
		}
		InitCloudController(mCloudController);
		mContainer = MapRootManagerProxy.MyContainer;
		if ((Object)(object)mContainer != (Object)null)
		{
			if (mContainer.Inited)
			{
				AddListen();
			}
			else
			{
				mContainer.OnInited += OnContainerInited;
			}
		}
		mGridVisibilityAgent.OnPosVisibilityUpdate += GridVisibilityAgent_OnPosVisibilityUpdate;
	}

	protected override void Unload()
	{
		if ((Object)(object)mContainer != (Object)null)
		{
			mContainer.OnInited -= OnContainerInited;
		}
		RemoveListen();
		if (mGridVisibilityAgent != null)
		{
			mGridVisibilityAgent.OnPosVisibilityUpdate -= GridVisibilityAgent_OnPosVisibilityUpdate;
		}
		mGridVisibilityAgent = null;
		mGridGroundComponent = null;
		mContainer = null;
		mUnlockCellSrcPosOverridePos = null;
		mBanCloudControllerReveal = false;
		mBanCloudPosList.Clear();
		base.Unload();
	}

	public void SetUnlockCellSrcPosOverridePos(Pos2d? pos)
	{
		mUnlockCellSrcPosOverridePos = pos;
	}

	public void BanCloudControllerReveal(bool ban)
	{
		mBanCloudControllerReveal = ban;
		if (mBanCloudControllerReveal)
		{
			return;
		}
		Pos2d unlockCellSrcPos = GetUnlockCellSrcPos();
		foreach (Pos2d mBanCloudPos in mBanCloudPosList)
		{
			CloudControllerRevealPos(mBanCloudPos, unlockCellSrcPos);
		}
		mBanCloudPosList.Clear();
	}

	private void AddListen()
	{
		if (mGridVisibilityAgent != null)
		{
			mGridVisibilityAgent.OnOneCellUnlock += GridVisibilityAgent_OnOneCellUnlock;
			mGridVisibilityAgent.Handle.OnMultiCellsUnlock += GridVisibilityAgent_OnMultiCellsUnlock;
		}
	}

	private void RemoveListen()
	{
		if (mGridVisibilityAgent != null)
		{
			mGridVisibilityAgent.OnOneCellUnlock -= GridVisibilityAgent_OnOneCellUnlock;
			mGridVisibilityAgent.Handle.OnMultiCellsUnlock -= GridVisibilityAgent_OnMultiCellsUnlock;
		}
	}

	private void OnContainerInited()
	{
		if ((Object)(object)mContainer != (Object)null)
		{
			mContainer.OnInited -= OnContainerInited;
		}
		AddListen();
	}

	private void GridVisibilityAgent_OnPosVisibilityUpdate(Pos2d pos, bool preVi, bool postVi, bool forRegionActive)
	{
		OnPosVisibilityUpdate?.Invoke(pos, preVi, postVi);
	}

	private Pos2d GetUnlockCellSrcPos()
	{
		if (mUnlockCellSrcPosOverridePos.HasValue)
		{
			return mUnlockCellSrcPosOverridePos.Value;
		}
		FogCharacterData character = Player.Character;
		EcEntityIdentifier id = character.FindWorldTransferAction();
		MyEntity entity = MapRootManagerProxy.MyContainer.GetEntity(id);
		if ((Object)(object)entity != (Object)null)
		{
			IFogTransferClient component = Player.GetTransferClient(entity);
			if (component != null && component.Component != null)
			{
				return component.Component.Pos;
			}
		}
		return Player.MyMeUiGridPos ?? character.GridPos;
	}

	private void GridVisibilityAgent_OnOneCellUnlock(Pos2d pos, bool showAnima)
	{
		if (!((Object)(object)mCloudController == (Object)null))
		{
			if (showAnima)
			{
				Pos2d unlockCellSrcPos = GetUnlockCellSrcPos();
				CloudControllerRevealPos(pos, unlockCellSrcPos);
			}
			else
			{
				CloudControllerRemovePos(pos);
			}
		}
	}

	private void GridVisibilityAgent_OnMultiCellsUnlock(HashSet<Pos2d> unlockPosInfoList, bool showAnima)
	{
		if ((Object)(object)mCloudController == (Object)null)
		{
			return;
		}
		if (showAnima)
		{
			CloudRevealByDist(unlockPosInfoList, GetUnlockCellSrcPos());
			return;
		}
		foreach (Pos2d unlockPosInfo in unlockPosInfoList)
		{
			CloudControllerRemovePos(unlockPosInfo);
		}
	}

	private void CloudRevealByDist(HashSet<Pos2d> unlockPosInfoList, Pos2d mePos)
	{
		foreach (Pos2d unlockPosInfo in unlockPosInfoList)
		{
			CloudControllerRevealPos(unlockPosInfo, mePos);
		}
	}

	private void CloudControllerRevealPos(Pos2d pos, Pos2d playerPos)
	{
		if (mBanCloudControllerReveal)
		{
			mBanCloudPosList.Add(pos);
		}
		else
		{
			mCloudController.Reveal(pos, playerPos);
		}
	}

	private void CloudControllerRemovePos(Pos2d pos)
	{
		mCloudController.Remove(pos);
	}

	private void InitCloudController(CloudController2 cloudController)
	{
		//IL_006b: Unknown result type (might be due to invalid IL or missing references)
		//IL_0075: Unknown result type (might be due to invalid IL or missing references)
		//IL_00b5: Unknown result type (might be due to invalid IL or missing references)
		if (!((Object)(object)cloudController == (Object)null))
		{
			Transform transform = ((Component)cloudController.Cloud).transform;
			FogGroundInfo info = mGridGroundComponent.Info;
			Pos2d pos2d = new Pos2d(info.Size.X / 2, info.Size.Y / 2);
			transform.localPosition = new Vector3((float)pos2d.X + info.OriginPos.x, (float)pos2d.Y + info.OriginPos.y, transform.localPosition.z);
			transform.localScale = new Vector3((float)info.Size.X * 1f * 1.5f, (float)info.Size.Y * 1f * 1.5f, 1f);
			cloudController.Initialize(mGridVisibilityAgent, mGridGroundComponent);
		}
	}
}

}
