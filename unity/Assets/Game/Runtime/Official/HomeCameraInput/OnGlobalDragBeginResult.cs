using System.Runtime.CompilerServices;
using UnityEngine;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeCamera
{
public struct OnGlobalDragBeginResult : IInputOperationResult
{
	public Vector2 ScreenPos { get; private set; }
	public OnGlobalDragBeginResult(Vector2 screenPos)
	{
		ScreenPos = screenPos;
	}
	public static implicit operator OnGlobalDragBeginResult(Vector2 screenPos)
	{
		return new OnGlobalDragBeginResult(screenPos);
	}
	public static implicit operator OnGlobalDragBeginResult(Vector3 screenPos)
	{
		return new OnGlobalDragBeginResult(CameraInputVectorCast.Convert(screenPos));
	}
	public static implicit operator Vector2(OnGlobalDragBeginResult result)
	{
		return result.ScreenPos;
	}
	public static implicit operator Vector3(OnGlobalDragBeginResult result)
	{
		return CameraInputVectorCast.Convert(result.ScreenPos);
	}
}
}
