// Original current client body; see current-entity-story-operations source receipt.
using Object = UnityEngine.Object;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityWorldStages;
using Zjcs.Official.EntityStageOperations;
using Zjcs.Official.EntityLifecycle;
using System.Threading;
using Cysharp.Threading.Tasks;


namespace Zjcs.Official.EntityStoryOperations
{
public interface IDialogInitiator
{
	UniTask<bool> ProcessAction(DialogInitiatorActionType type, CancellationToken token, IDialogInitiatorActionParam param = null);
}

}
