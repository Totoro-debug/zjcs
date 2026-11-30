using UnityEngine;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeCamera
{
public class GlobalDragOperation : InputOperationBase<OnGlobalDragResult>
{
	private const float kDraggingSqrOffsetThread = 1f;
	private GlobalDragBeginOperation mGlobalDragBeginOperation = new GlobalDragBeginOperation();
	private bool mDragBegan;
	public override InputOperationLayer Layer => InputOperationLayer.GlobalInput;
	public override bool UpdateResult()
	{
		if (!mDragBegan)
		{
			mDragBegan = mGlobalDragBeginOperation.UpdateResult();
			return false;
		}
		if (!CameraPointerInput.GetMouseButton(0))
		{
			mDragBegan = false;
			return false;
		}
		Vector2 draggingScreenPos = Result.DraggingScreenPos;
		Vector2 limitInScreenPos = GetLimitInScreenPos(CameraInputVectorCast.Convert(CameraPointerInput.MousePosition));
		Vector2 val = draggingScreenPos - limitInScreenPos;
		bool moved = val.sqrMagnitude >= 1f;
		Result = new OnGlobalDragResult(mGlobalDragBeginOperation.Result, limitInScreenPos, moved);
		return true;
	}
}
}
