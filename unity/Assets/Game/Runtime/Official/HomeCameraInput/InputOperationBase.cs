using System;
using UnityEngine;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeCamera
{
public abstract class InputOperationBase<T> : IInputOperation where T : IInputOperationResult
{
	public abstract InputOperationLayer Layer { get; }
	public Type ResultType => typeof(T);
	public int LayerHashCode { get; private set; }
	public int ResultTypeHashCode { get; private set; }
	public T Result { get; protected set; }
	public abstract bool UpdateResult();
	public InputOperationBase()
	{
		LayerHashCode = Layer.GetHashCode();
		ResultTypeHashCode = ResultType.GetHashCode();
	}
	public void Call(Delegate callback)
	{
		try
		{
			((Action<T>)callback)(Result);
		}
		catch (Exception exception)
		{
			UnityEngine.Debug.LogException(exception);
		}
	}
	protected Vector2 GetLimitInScreenPos(Vector2 pos)
	{
		return new Vector2(Mathf.Clamp(pos.x, 0f, (float)Screen.width), Mathf.Clamp(pos.y, 0f, (float)Screen.height));
	}
	protected bool CheckInScreen(Vector2 pos)
	{
		if (pos.x >= 0f && pos.y >= 0f && pos.x <= (float)Screen.width)
		{
			return pos.y <= (float)Screen.height;
		}
		return false;
	}
}
}
