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
public class MapInput : MonoBehaviour
{
	public IMapRootInputSupport MapInputProxy { get; set; }

	public IInputOperationModule InputOperationModule { get; set; }

	private void Awake()
	{
		InputOperationModule.HookOnInput<OnGameObjectClickResult>(OnGameObjectClick);
	}

	private void OnDestroy()
	{
		InputOperationModule.UnhookOnInput<OnGameObjectClickResult>(OnGameObjectClick);
	}

	private void OnGameObjectClick(OnGameObjectClickResult reuslt)
	{
		//IL_0036: Unknown result type (might be due to invalid IL or missing references)
		if (CanClickGo(reuslt.Value.Target) && ((Behaviour)this).isActiveAndEnabled)
		{
			MapInputProxy?.ClickPos(reuslt.Value.WorldPos, isLogicClick: false);
		}
		bool CanClickGo(GameObject targetGo)
		{
			if ((Object)(object)targetGo == (Object)(object)((Component)this).gameObject)
			{
				return true;
			}
			MyEntity myEntity = default;
			if (targetGo.TryGetComponent<MyEntity>(out myEntity))
			{
				return true;
			}
			ColliderEntityInputRedirectSupporter colliderEntityInputRedirectSupporter = default;
			return targetGo.TryGetComponent<ColliderEntityInputRedirectSupporter>(out colliderEntityInputRedirectSupporter);
		}
	}
}

}
