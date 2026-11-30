using UnityEngine;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeCamera
{
public class GlobalPointerHoldOperation : InputOperationBase<OnGlobalPointerHoldResult>
{
	private GlobalPointerDownOperation mGlobalPointerDownOperation = new GlobalPointerDownOperation();
	private bool mPointerDown;
	public override InputOperationLayer Layer => InputOperationLayer.GlobalInput;
	public override bool UpdateResult()
	{
		if (!mPointerDown)
		{
			mPointerDown = mGlobalPointerDownOperation.UpdateResult();
			return false;
		}
		if (!CameraPointerInput.GetMouseButton(0))
		{
			mPointerDown = false;
			return false;
		}
		Result = GetLimitInScreenPos(CameraInputVectorCast.Convert(CameraPointerInput.MousePosition));
		return true;
	}
}
}
