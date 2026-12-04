// Original current client body; see current-entity-story-operations source receipt.
using Object = UnityEngine.Object;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityWorldStages;
using Zjcs.Official.EntityStageOperations;
using Zjcs.Official.EntityLifecycle;

namespace Zjcs.Official.EntityStoryOperations
{
public class ECWorldStageInteractionOperationOnlyStory : ECWorldStageInteractionOperationStoryBase
{
	public ECWorldStageInteractionOperationItemData StoryEndOperation;

	protected override void OnStoryEnd()
	{
		base.OnStoryEnd();
		StoryEndOperation.InteractionOperation?.DoOper(mServiceProvider, mECWorldStageStateData);
	}

	public override void Release()
	{
		StoryEndOperation.InteractionOperation?.Release();
		base.Release();
	}
}

}
