using UnityEngine;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeCamera
{
public class GameObjectZoomEndOperation : GameObjectInputOperationBase<OnGameObjectZoomEndResult>
{
	private GlobalZoomEndOperation mGlobalZoomEndOperation = new GlobalZoomEndOperation();
	public override bool UpdateResult()
	{
		if (!Valid)
		{
			return false;
		}
		if (!mGlobalZoomEndOperation.UpdateResult())
		{
			return false;
		}
		GameObjectInputResult hitResult = GetHitResult(mGlobalZoomEndOperation.Result.ScreenPos);
		if ((Object)(object)hitResult.Target == (Object)null)
		{
			return false;
		}
		Result = new OnGameObjectZoomEndResult(hitResult.Target, hitResult.WorldPos, mGlobalZoomEndOperation.Result.ZoomFactor);
		return true;
	}
}
}
