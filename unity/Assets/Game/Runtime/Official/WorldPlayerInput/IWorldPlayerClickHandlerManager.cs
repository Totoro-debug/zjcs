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
public interface IWorldPlayerClickHandlerManager
{
	public delegate bool ClickHandleDelegate(long playerId, bool isMyself);

	void RegisterHandler(ClickHandleDelegate handler);

	void RemoveHandler(ClickHandleDelegate handler);

	bool TryHandleClick(long playerId, bool isMyself);
}
}
