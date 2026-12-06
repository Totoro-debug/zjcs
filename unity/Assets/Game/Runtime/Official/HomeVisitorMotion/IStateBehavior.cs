// Selected official visitor state machine; see its source receipt.
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeVisitorSpots;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeVisitorMotion
{
public interface IStateBehavior
{
	void OnEnter(IStateContext context);

	void OnUpdate(IStateContext context, float deltaTime);

	void OnExit(IStateContext context);
}
}
