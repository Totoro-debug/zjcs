namespace Zjcs.Official.HomeCamera
{
public class GlobalZoomBeginOperation : InputOperationBase<OnGlobalZoomBeginResult>
{
	private GlobalZoomOperation mGlobalZoomOperation = new GlobalZoomOperation();
	private bool mZooming;
	public override InputOperationLayer Layer => InputOperationLayer.GlobalInput;
	public override bool UpdateResult()
	{
		if (mGlobalZoomOperation.UpdateResult())
		{
			if (mZooming)
			{
				return false;
			}
			Result = new OnGlobalZoomBeginResult(mGlobalZoomOperation.Result.ScreenPos, mGlobalZoomOperation.Result.ZoomFactor);
			mZooming = true;
			return true;
		}
		mZooming = false;
		return false;
	}
}
}
