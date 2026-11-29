using UnityEngine;
namespace Zjcs.Official.HomeCamera
{

public struct OnGlobalZoomResult : IInputOperationResult
{
	public Vector2 ScreenPos { get; private set; }

	public float ZoomFactor { get; private set; }

	public OnGlobalZoomResult(Vector2 screenPos, float zoomFactor)
	{
		ScreenPos = screenPos;
		ZoomFactor = zoomFactor;
	}
}

}
