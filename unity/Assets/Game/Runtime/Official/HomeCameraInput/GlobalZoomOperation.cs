using UnityEngine;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeCamera
{
public class GlobalZoomOperation : InputOperationBase<OnGlobalZoomResult>
{
	public override InputOperationLayer Layer => InputOperationLayer.GlobalInput;
	public override bool UpdateResult()
	{
		if (CameraPointerInput.TouchCount >= 2)
		{
			Touch touch = CameraPointerInput.GetTouch(0);
			Touch touch2 = CameraPointerInput.GetTouch(1);
			if ((int)touch2.phase == 0)
			{
				return false;
			}
			if ((int)touch.phase != 1 && (int)touch2.phase != 1)
			{
				return false;
			}
			Vector2 val = touch.position - touch.deltaPosition;
			Vector2 val2 = touch2.position - touch2.deltaPosition;
			float num = Vector2.Distance(touch.position, touch2.position);
			float num2 = Vector2.Distance(val, val2);
			if (num <= 0.001f || num2 <= 0.001f)
			{
				return false;
			}
			float zoomFactor = 1f - num / num2;
			Result = new OnGlobalZoomResult(Vector2.Lerp(touch.position, touch2.position, 0.5f), zoomFactor);
			return true;
		}
		return false;
	}
}
}
