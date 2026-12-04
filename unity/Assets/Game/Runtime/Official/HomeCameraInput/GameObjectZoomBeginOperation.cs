using UnityEngine;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeCamera
{
public class GameObjectZoomBeginOperation : GameObjectInputOperationBase<OnGameObjectZoomBeginResult>
{
	private GlobalZoomBeginOperation mGlobalZoomBegin = new GlobalZoomBeginOperation();
	public override bool UpdateResult()
	{
		if (!Valid)
		{
			return false;
		}
		if (!mGlobalZoomBegin.UpdateResult())
		{
			return false;
		}
		GameObjectInputResult hitResult = GetHitResult(mGlobalZoomBegin.Result.ScreenPos);
		if ((Object)(object)hitResult.Target == (Object)null)
		{
			return false;
		}
		Result = new OnGameObjectZoomBeginResult(hitResult.Target, hitResult.WorldPos, mGlobalZoomBegin.Result.ZoomFactor);
		return true;
	}
}
}
