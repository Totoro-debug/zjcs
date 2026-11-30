using UnityEngine;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeCamera
{
public class GlobalPointerDownOperation : InputOperationBase<OnGlobalPointerDownResult>
{
	public override InputOperationLayer Layer => InputOperationLayer.GlobalInput;
	public override bool UpdateResult()
	{
		if (!CameraPointerInput.GetMouseButtonDown(0))
		{
			return false;
		}
		Vector2 pos = CameraInputVectorCast.Convert(CameraPointerInput.MousePosition);
		if (!CheckInScreen(pos))
		{
			return false;
		}
		Result = GetLimitInScreenPos(pos);
		return true;
	}
}
}
