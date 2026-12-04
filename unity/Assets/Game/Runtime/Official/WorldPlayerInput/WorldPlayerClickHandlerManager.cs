using System;
using System.Collections.Generic;
using UnityEngine;
using Cysharp.Threading.Tasks;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.EntityWorldInput;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeTerrain.Common;
using Object = UnityEngine.Object;
namespace Zjcs.Official.WorldPlayerInput
{

public class WorldPlayerClickHandlerManager : IWorldPlayerClickHandlerManager
{
	private List<IWorldPlayerClickHandlerManager.ClickHandleDelegate> mHandlers = new List<IWorldPlayerClickHandlerManager.ClickHandleDelegate>();

	public void RegisterHandler(IWorldPlayerClickHandlerManager.ClickHandleDelegate handler)
	{
		if (handler == null)
		{
			UnityEngine.Debug.LogError("Official playable diagnostic");
		}
		else if (mHandlers.Contains(handler))
		{
			UnityEngine.Debug.LogWarning("Official playable diagnostic");
		}
		else
		{
			mHandlers.Add(handler);
		}
	}

	public void RemoveHandler(IWorldPlayerClickHandlerManager.ClickHandleDelegate handler)
	{
		if (handler != null)
		{
			mHandlers.Remove(handler);
		}
	}

	public bool TryHandleClick(long playerId, bool isMyself)
	{
		if (mHandlers == null || mHandlers.Count == 0)
		{
			return false;
		}
		foreach (IWorldPlayerClickHandlerManager.ClickHandleDelegate mHandler in mHandlers)
		{
			try
			{
				if (mHandler(playerId, isMyself))
				{
					return true;
				}
			}
			catch (Exception exception)
			{
				UnityEngine.Debug.LogException(exception);
			}
		}
		return false;
	}
}
}
