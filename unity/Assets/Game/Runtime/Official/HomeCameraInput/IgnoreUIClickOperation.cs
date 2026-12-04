namespace Zjcs.Official.HomeCamera
{
public class IgnoreUIClickOperation : IgnoreUIInputOperationBase<OnIgnoreUIClickResult>
{
	private GlobalPointerDownOperation mGlobalPointerDownOperation = new GlobalPointerDownOperation();
	private GlobalClickOperation mGlobalClickOperation = new GlobalClickOperation();
	private bool mDownCheck;
	public override bool UpdateResult()
	{
		if (mGlobalPointerDownOperation.UpdateResult())
		{
			mDownCheck = !IsCoveredByUI(mGlobalPointerDownOperation.Result.ScreenPos);
		}
		if (!mGlobalClickOperation.UpdateResult())
		{
			return false;
		}
		if (!mDownCheck)
		{
			return false;
		}
		Result = mGlobalPointerDownOperation.Result.ScreenPos;
		mDownCheck = false;
		return true;
	}
}
}
