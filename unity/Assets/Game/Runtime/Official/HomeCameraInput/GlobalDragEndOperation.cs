namespace Zjcs.Official.HomeCamera
{
public class GlobalDragEndOperation : InputOperationBase<OnGlobalDragEndResult>
{
	private bool mDragging;
	private GlobalDragOperation mOnGlobalDragOperation = new GlobalDragOperation();
	public override InputOperationLayer Layer => InputOperationLayer.GlobalInput;
	public override bool UpdateResult()
	{
		if (mOnGlobalDragOperation.UpdateResult())
		{
			mDragging = true;
			return false;
		}
		if (!mDragging)
		{
			return false;
		}
		mDragging = false;
		Result = new OnGlobalDragEndResult(mOnGlobalDragOperation.Result.BeginScreenPos, mOnGlobalDragOperation.Result.DraggingScreenPos);
		return true;
	}
}
}
