using UnityEngine;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeCamera
{
public class GlobalClickOperation : InputOperationBase<OnGlobalClickResult>
{
	private const float kClickOffsetThread = 20f;
	private GlobalPointerDownOperation mGlobalPointerDownOperation = new GlobalPointerDownOperation();
	private bool mPointerDown;
	public const float kClickOffsetThreadSqr = 400f;
	public override InputOperationLayer Layer => InputOperationLayer.GlobalInput;
	public override bool UpdateResult()
	{
		if (!mPointerDown)
		{
			mPointerDown = mGlobalPointerDownOperation.UpdateResult();
			return false;
		}
		Vector3 mousePosition = CameraPointerInput.MousePosition;
		Vector3 val = (Vector3)mGlobalPointerDownOperation.Result - mousePosition;
		if (val.sqrMagnitude >= 400f)
		{
			mPointerDown = false;
			return false;
		}
		if (!CameraPointerInput.GetMouseButtonUp(0))
		{
			return false;
		}
		Result = mGlobalPointerDownOperation.Result.ScreenPos;
		mPointerDown = false;
		return true;
	}
}
}
