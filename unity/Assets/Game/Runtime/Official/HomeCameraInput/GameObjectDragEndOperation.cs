using UnityEngine;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeCamera
{
public class GameObjectDragEndOperation : GameObjectInputOperationBase<OnGameObjectDragEndResult>
{
	private GlobalDragEndOperation mGlobalDragEndOperation = new GlobalDragEndOperation();
	public override bool UpdateResult()
	{
		if (!Valid)
		{
			return false;
		}
		if (!mGlobalDragEndOperation.UpdateResult())
		{
			return false;
		}
		Result = GetHitResult(mGlobalDragEndOperation.Result.EndScreenPos);
		return (Object)(object)Result.Value.Target != (Object)null;
	}
}
}
