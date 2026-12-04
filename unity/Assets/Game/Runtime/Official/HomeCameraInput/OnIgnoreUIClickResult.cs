using System.Runtime.CompilerServices;
using UnityEngine;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeCamera
{
public struct OnIgnoreUIClickResult : IInputOperationResult
{
	public Vector2 ScreenPos { get; private set; }
	public OnIgnoreUIClickResult(Vector2 screenPos)
	{
		ScreenPos = screenPos;
	}
	public static implicit operator OnIgnoreUIClickResult(Vector2 screenPos)
	{
		return new OnIgnoreUIClickResult(screenPos);
	}
	public static implicit operator OnIgnoreUIClickResult(Vector3 screenPos)
	{
		return new OnIgnoreUIClickResult(CameraInputVectorCast.Convert(screenPos));
	}
	public static implicit operator Vector2(OnIgnoreUIClickResult result)
	{
		return result.ScreenPos;
	}
	public static implicit operator Vector3(OnIgnoreUIClickResult result)
	{
		return CameraInputVectorCast.Convert(result.ScreenPos);
	}
}
}
