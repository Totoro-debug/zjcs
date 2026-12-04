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
public class ECMapCharacterSpawnerView : ECViewBase
{
	[SerializeField]
	private MeMapCharacterExtendSupport mMeMapCharacterExtendSupportPrefab;

	public MeMapCharacterExtendSupport MeMapCharacterExtendSupportPrefab => mMeMapCharacterExtendSupportPrefab;
}

}
