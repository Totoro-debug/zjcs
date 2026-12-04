using System.Runtime.CompilerServices;
using UnityEngine;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeCamera
{
public struct OnGlobalClickResult : IInputOperationResult
{
	public Vector2 ScreenPos { get; private set; }
	public OnGlobalClickResult(Vector2 screenPos)
	{
		ScreenPos = screenPos;
	}
	public static implicit operator OnGlobalClickResult(Vector2 screenPos)
	{
		return new OnGlobalClickResult(screenPos);
	}
	public static implicit operator OnGlobalClickResult(Vector3 screenPos)
	{
		return new OnGlobalClickResult(CameraInputVectorCast.Convert(screenPos));
	}
	public static implicit operator Vector2(OnGlobalClickResult result)
	{
		return result.ScreenPos;
	}
	public static implicit operator Vector3(OnGlobalClickResult result)
	{
		return CameraInputVectorCast.Convert(result.ScreenPos);
	}
}
}
