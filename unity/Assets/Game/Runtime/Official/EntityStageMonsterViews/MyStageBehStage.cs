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
using UnityEngine;

namespace Zjcs.Official.EntityStageMonsterViews
{
public class MyStageBehStage : MyStageBehaviour<StageBehStageComponent, object>
{
	public MapMonsterLoader MonsterLoader;

	[SerializeField]
	private AwardDialogType mAwardDialogType;

	[SerializeField]
	private float mShowDelayTime;
}

}
