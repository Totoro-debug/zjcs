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

namespace Zjcs.Official.MapCharacterViews
{
public class MyMapMainCharacterAgent
{
	private IMyMapController mMyMapCharacter;

	private IMapMyCharacterManagerProxy mMapMyCharacterManager;

	private IMapCharacter Component => mMyMapCharacter.MapCharacter;

	public MyMapMainCharacterAgent(IMyMapController myMapCharacter, IMapMyCharacterManagerProxy mapMyCharacterManager)
	{
		mMyMapCharacter = myMapCharacter;
		mMapMyCharacterManager = mapMyCharacterManager;
	}

	public void OnIniting()
	{
		mMapMyCharacterManager.NotifyMeCharacterIniting(mMyMapCharacter);
	}

	public void OnInited()
	{
		mMapMyCharacterManager.NotifyMeCharacterInited(mMyMapCharacter);
	}

	public void OnStart()
	{
		MapCharacterCameraType cameraType = MapCharacterCameraType.Free;
		if (mMapMyCharacterManager.Context.TeamLeaderId.HasValue && mMapMyCharacterManager.Context.TeamLeaderId != mMapMyCharacterManager.Context.MainPlayerId)
		{
			cameraType = MapCharacterCameraType.Follow;
		}
		mMapMyCharacterManager.Context.SetCameraType(cameraType);
		Component.GridTransform.PosUpdatedEvent += GridTransform_OnPosUpdated;
	}

	public void OnEnd()
	{
		Component.GridTransform.PosUpdatedEvent -= GridTransform_OnPosUpdated;
	}

	private void GridTransform_OnPosUpdated(IMapCharacterGrid transform, Pos2d prePos)
	{
		OnCheckUnlockRegionForNonInteractableEnitity(transform.Pos);
	}

	private void OnCheckUnlockRegionForNonInteractableEnitity(Pos2d pos)
	{
		IMapCharacterContainer container = Component.Container;
		int classId = container.ClassId;
		if (mMapMyCharacterManager.Context.GetMapType(classId) == MapType.World)
		{
			int num = container.GridToRegion(container.ClassId, pos);
			if (num >= 0 && mMapMyCharacterManager.Context.GetMapRegionStatus(classId, num) != MapRegionStatus.Public && mMapMyCharacterManager.Context.GetRegionMaxProgress(classId, num) <= 0)
			{
				mMapMyCharacterManager.Context.UnlockRegionForNoInteraction(classId);
			}
		}
	}
}
}
