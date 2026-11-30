using System.Runtime.CompilerServices;
using UnityEngine;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeCamera
{
public struct OnGlobalPointerHoldResult : IInputOperationResult
{
	public Vector2 ScreenPos { get; private set; }
	public OnGlobalPointerHoldResult(Vector2 screenPos)
	{
		ScreenPos = screenPos;
	}
	public static implicit operator OnGlobalPointerHoldResult(Vector2 screenPos)
	{
		return new OnGlobalPointerHoldResult(screenPos);
	}
	public static implicit operator OnGlobalPointerHoldResult(Vector3 screenPos)
	{
		return new OnGlobalPointerHoldResult(CameraInputVectorCast.Convert(screenPos));
	}
	public static implicit operator Vector2(OnGlobalPointerHoldResult result)
	{
		return result.ScreenPos;
	}
	public static implicit operator Vector3(OnGlobalPointerHoldResult result)
	{
		return CameraInputVectorCast.Convert(result.ScreenPos);
	}
}
}
