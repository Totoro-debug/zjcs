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

public class WorldActorInputBlockManager : IWorldActorInputBlockManager
{
	private List<IWorldActorInputBlockManager.BlockCheckDelegate> mBlockHandlers = new List<IWorldActorInputBlockManager.BlockCheckDelegate>();

	public void RegisterBlockHandler(IWorldActorInputBlockManager.BlockCheckDelegate handler)
	{
		if (handler == null)
		{
			UnityEngine.Debug.LogError("Official playable diagnostic");
		}
		else if (mBlockHandlers.Contains(handler))
		{
			UnityEngine.Debug.LogWarning("Official playable diagnostic");
		}
		else
		{
			mBlockHandlers.Add(handler);
		}
	}

	public void RemoveBlockHandler(IWorldActorInputBlockManager.BlockCheckDelegate handler)
	{
		if (handler != null)
		{
			mBlockHandlers.Remove(handler);
		}
	}

	public bool ShouldBlock(long playerId)
	{
		if (mBlockHandlers == null || mBlockHandlers.Count == 0)
		{
			return false;
		}
		foreach (IWorldActorInputBlockManager.BlockCheckDelegate mBlockHandler in mBlockHandlers)
		{
			try
			{
				if (mBlockHandler(playerId))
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
