namespace Zjcs.Official.HomeCamera
{
public class IgnoreUIZoomBeginOperation : IgnoreUIInputOperationBase<OnIgnoreUIZoomBeginResult>
{
	private GlobalZoomBeginOperation mGlobalZoomBeginOperation = new GlobalZoomBeginOperation();
	public override bool UpdateResult()
	{
		if (!mGlobalZoomBeginOperation.UpdateResult())
		{
			return false;
		}
		if (IsCoveredByUI(mGlobalZoomBeginOperation.Result.ScreenPos))
		{
			return false;
		}
		Result = new OnIgnoreUIZoomBeginResult(mGlobalZoomBeginOperation.Result.ScreenPos, mGlobalZoomBeginOperation.Result.ZoomFactor);
		return true;
	}
}
}
