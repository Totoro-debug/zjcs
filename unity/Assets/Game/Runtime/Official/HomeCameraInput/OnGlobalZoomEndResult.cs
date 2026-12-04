using System.Runtime.CompilerServices;
using UnityEngine;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeCamera
{
public struct OnGlobalZoomEndResult : IInputOperationResult
{
	public Vector2 ScreenPos { get; private set; }
	public float ZoomFactor { get; private set; }
	public OnGlobalZoomEndResult(Vector2 screenPos, float zoomFactor)
	{
		ScreenPos = screenPos;
		ZoomFactor = zoomFactor;
	}
}
}
