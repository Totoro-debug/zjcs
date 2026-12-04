using UnityEngine;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeCamera
{
public class GameObjectZoomOperation : GameObjectInputOperationBase<OnGameObjectZoomResult>
{
	private GlobalZoomOperation mGlobalZoomOperation = new GlobalZoomOperation();
	public override bool UpdateResult()
	{
		if (!Valid)
		{
			return false;
		}
		if (!mGlobalZoomOperation.UpdateResult())
		{
			return false;
		}
		GameObjectInputResult hitResult = GetHitResult(mGlobalZoomOperation.Result.ScreenPos);
		if ((Object)(object)hitResult.Target == (Object)null)
		{
			return false;
		}
		Result = new OnGameObjectZoomResult(hitResult.Target, hitResult.WorldPos, mGlobalZoomOperation.Result.ZoomFactor);
		return true;
	}
}
}
