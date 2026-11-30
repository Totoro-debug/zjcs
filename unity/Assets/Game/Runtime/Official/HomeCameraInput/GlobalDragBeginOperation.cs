using UnityEngine;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeCamera
{
public class GlobalDragBeginOperation : InputOperationBase<OnGlobalDragBeginResult>
{
	private enum DragState
	{
		None,
		WaitToBegin,
		Dragging
	}
	private GlobalPointerHoldOperation mGlobalPointerHoldOperation = new GlobalPointerHoldOperation();
	private Vector2 mDragBeginPos;
	private DragState mDragState;
	public override InputOperationLayer Layer => InputOperationLayer.GlobalInput;
	public override bool UpdateResult()
	{
		if (!mGlobalPointerHoldOperation.UpdateResult())
		{
			mDragState = DragState.None;
			return false;
		}
		switch (mDragState)
		{
		case DragState.None:
			mDragBeginPos = mGlobalPointerHoldOperation.Result;
			mDragState = DragState.WaitToBegin;
			return false;
		case DragState.Dragging:
			return false;
		default:
		{
			Vector2 val = (Vector2)mGlobalPointerHoldOperation.Result - mDragBeginPos;
			if (val.sqrMagnitude < 400f)
			{
				return false;
			}
			mDragState = DragState.Dragging;
			Result = mDragBeginPos;
			return true;
		}
		}
	}
}
}
