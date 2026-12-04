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
using UnityEngine;


namespace Zjcs.Official.MapRootViews
{
public class MeMapCharacterExtendSupport : MonoBehaviour, IMyEntityStartEventReceiver, IMyEntityRemoveEventReceiver
{
	[SerializeField]
	private CharacterRegionLightHandler mRegionLightHandler;

	private MyEntity myEntity;

	public CharacterRegionLightHandler RegionLightHandler => mRegionLightHandler;

	private void Awake()
	{
		myEntity = ((Component)this).GetComponentInParent<MyEntity>();
		myEntity.StartEvent += (IMyEntityStartEventReceiver)this;
		myEntity.RemoveEvent += (IMyEntityRemoveEventReceiver)this;
	}

	private void OnDestroy()
	{
		OnEntityRemove();
		myEntity.StartEvent -= (IMyEntityStartEventReceiver)this;
		myEntity.RemoveEvent -= (IMyEntityRemoveEventReceiver)this;
	}

	void IMyEntityStartEventReceiver.MyEntity_OnStart(MyEntity entity, bool newEntity)
	{
		OnEntityStart();
	}

	void IMyEntityRemoveEventReceiver.MyEntity_OnRemove(MyEntity entity)
	{
		OnEntityRemove();
	}

	private void OnEntityStart()
	{
		mRegionLightHandler.OnEntityStart(myEntity);
	}

	private void OnEntityRemove()
	{
		mRegionLightHandler.OnEntityRemove();
	}
}

}
