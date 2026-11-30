namespace Zjcs.Official.HomeCamera
{
public class IgnoreUIDragBeginOperation : IgnoreUIInputOperationBase<OnIgnoreUIDragBeginResult>
{
	private GlobalDragBeginOperation mGlobalDragBeginOperation = new GlobalDragBeginOperation();
	public override bool UpdateResult()
	{
		if (!mGlobalDragBeginOperation.UpdateResult())
		{
			return false;
		}
		if (IsCoveredByUI(mGlobalDragBeginOperation.Result.ScreenPos))
		{
			return false;
		}
		Result = mGlobalDragBeginOperation.Result.ScreenPos;
		return true;
	}
}
}
