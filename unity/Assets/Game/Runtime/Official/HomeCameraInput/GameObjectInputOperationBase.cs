using UnityEngine;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeCamera
{
public abstract class GameObjectInputOperationBase<T> : IgnoreUIInputOperationBase<T> where T : IInputOperationResult
{
	public override InputOperationLayer Layer => InputOperationLayer.GameObjectInput;
	protected bool Valid => (Object)(object)Camera.main != (Object)null;
	protected GameObjectInputResult GetHitResult(Vector2 screenPos)
	{
		if (IsCoveredByUI(screenPos))
		{
			return new GameObjectInputResult(null, CameraInputVectorCast.Convert(Camera.main.ScreenToWorldPoint(CameraInputVectorCast.Convert(screenPos))));
		}
		RaycastHit val = default;
		if (!Physics.Raycast(Camera.main.ScreenPointToRay(CameraInputVectorCast.Convert(screenPos)), out val, 1000f))
		{
			return new GameObjectInputResult(null, CameraInputVectorCast.Convert(Camera.main.ScreenToWorldPoint(CameraInputVectorCast.Convert(screenPos))));
		}
		return new GameObjectInputResult(((Component)val.collider).gameObject, CameraInputVectorCast.Convert(val.point));
	}
}
}
