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
public interface IWorldActorInputBlockManager
{
	public delegate bool BlockCheckDelegate(long playerId);

	void RegisterBlockHandler(BlockCheckDelegate handler);

	void RemoveBlockHandler(BlockCheckDelegate handler);

	bool ShouldBlock(long playerId);
}
}
