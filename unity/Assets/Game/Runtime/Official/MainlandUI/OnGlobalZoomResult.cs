// Fixed source current source; source math, serialized fields and update order retained.
using UnityEngine;
using Object = UnityEngine.Object;
namespace Zjcs.Official.MainlandUI
{
public struct OnGlobalZoomResult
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
