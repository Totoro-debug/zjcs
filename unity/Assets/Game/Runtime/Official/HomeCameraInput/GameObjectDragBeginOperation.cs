using UnityEngine;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeCamera
{
public class GameObjectDragBeginOperation : GameObjectInputOperationBase<OnGameObjectDragBeginResult>
{
	private GlobalDragBeginOperation mGlobalDragBeginOperation = new GlobalDragBeginOperation();
	public override bool UpdateResult()
	{
		if (!Valid)
		{
			return false;
		}
		if (!mGlobalDragBeginOperation.UpdateResult())
		{
			return false;
		}
		Result = GetHitResult(mGlobalDragBeginOperation.Result.ScreenPos);
		return (Object)(object)Result.Value.Target != (Object)null;
	}
}
}
