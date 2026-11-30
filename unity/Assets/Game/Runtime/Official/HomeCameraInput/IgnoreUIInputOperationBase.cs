using UnityEngine;
using Object = UnityEngine.Object;
using UnityEngine.EventSystems;
namespace Zjcs.Official.HomeCamera
{
public abstract class IgnoreUIInputOperationBase<T> : InputOperationBase<T> where T : IInputOperationResult
{
	public IEventSystemManager EventSystemManager { get; set; }
	public override InputOperationLayer Layer => InputOperationLayer.IgnoreUIInput;
	protected bool IsCoveredByUI(Vector2 screenPos)
	{
		if (!EventSystemManager.EventSystemValid)
		{
			return false;
		}
		RaycastResult raycastResult;
		return EventSystemManager.TryGetFirstRaycastResult(screenPos, out raycastResult);
	}
}
}
