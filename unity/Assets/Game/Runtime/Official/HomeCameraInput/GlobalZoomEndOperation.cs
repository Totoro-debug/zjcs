namespace Zjcs.Official.HomeCamera
{
public class GlobalZoomEndOperation : InputOperationBase<OnGlobalZoomEndResult>
{
	private GlobalZoomOperation mGlobalZoomOperation = new GlobalZoomOperation();
	private bool mZooming;
	public override InputOperationLayer Layer => InputOperationLayer.GlobalInput;
	public override bool UpdateResult()
	{
		if (mGlobalZoomOperation.UpdateResult())
		{
			mZooming = true;
			return false;
		}
		if (!mZooming)
		{
			return false;
		}
		mZooming = false;
		Result = new OnGlobalZoomEndResult(mGlobalZoomOperation.Result.ScreenPos, mGlobalZoomOperation.Result.ZoomFactor);
		return true;
	}
}
}
