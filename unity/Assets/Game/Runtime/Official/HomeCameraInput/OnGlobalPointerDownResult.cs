using System.Runtime.CompilerServices;
using UnityEngine;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeCamera
{
public struct OnGlobalPointerDownResult : IInputOperationResult
{
	public Vector2 ScreenPos { get; private set; }
	public OnGlobalPointerDownResult(Vector2 screenPos)
	{
		ScreenPos = screenPos;
	}
	public static implicit operator OnGlobalPointerDownResult(Vector2 screenPos)
	{
		return new OnGlobalPointerDownResult(screenPos);
	}
	public static implicit operator OnGlobalPointerDownResult(Vector3 screenPos)
	{
		return new OnGlobalPointerDownResult(CameraInputVectorCast.Convert(screenPos));
	}
	public static implicit operator Vector2(OnGlobalPointerDownResult result)
	{
		return result.ScreenPos;
	}
	public static implicit operator Vector3(OnGlobalPointerDownResult result)
	{
		return CameraInputVectorCast.Convert(result.ScreenPos);
	}
}
}
