// Current official navigation implementation; see the source manifest.
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeEntityBindings;
namespace Zjcs.Official.HomeNavigation
{
public sealed class HomeActorChannelActionRequest
{
	public long ActorId;

	public HomeCharacterType ActorType;

	public AssetGuidProxy<ScriptableObject> ActionGraphProxy;

	public Vector3 ExitRouteNodeWorldPosition;
}
}
