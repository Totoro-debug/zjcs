// Current original implementation; shared state and formula calls use explicit bindings.
using Object = UnityEngine.Object;
using System;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityWorldInput;
using Zjcs.Official.EntityWorldStages;
using Zjcs.Official.EntityStageOperations;
using Zjcs.Official.MapMonsterLoading;
using Zjcs.Official.World;
using WorldStageComponent = Zjcs.Official.EntityWorldStages.ECWorldStageStateData;
using StageBehStageComponent = Zjcs.Official.EntityStageMonsterViews.StageBehStageComponentData;
using System;

namespace Zjcs.Official.EntityStageMonsterViews
{
[Serializable]
public class ECWorldStageInteractionOperationClick : ECWorldStageInteractionOperationBase
{
	public override bool DoOper(IServiceProvider serviceProvider, WorldStageComponent worldStageComponent)
	{
		if (worldStageComponent == null)
		{
			return false;
		}
		StartStage(worldStageComponent, 0);
		return true;
	}

	public override bool ExistOperation<T>()
	{
		return OperationIsThis<T>();
	}
}

}
