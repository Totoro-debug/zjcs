using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.ProfessionUI;
using Object = UnityEngine.Object;
namespace Zjcs.Official.MapUniformFloat
{

public interface IEntityUniformFloatMovementTarget
{
	bool EntityEnted { get; }

	void FollowMove(Vector3 offset);

	void StopFollow();
}
}
