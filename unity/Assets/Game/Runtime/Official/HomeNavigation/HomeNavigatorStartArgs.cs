// Current official navigation implementation; see the source manifest.
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeEntityBindings;
namespace Zjcs.Official.HomeNavigation
{
public readonly struct HomeNavigatorStartArgs
{
	public readonly long ActorId;

	public readonly HomeCharacterType ActorType;

	public readonly string CurrentSpaceId;

	public readonly string CurrentUnitId;

	public readonly string CurrentPointId;

	public readonly string CurrentRouteNodeId;

	public readonly bool HasTemporaryRouteEdgeStart;

	public readonly HomeTemporaryRouteEdgePosition TemporaryRouteEdgeStart;

	public readonly string TargetSpaceId;

	public readonly string TargetUnitId;

	public readonly string TargetPointId;

	public readonly float MoveSpeed;

	public HomeNavigatorStartArgs(long actorId, HomeCharacterType actorType, string currentSpaceId, string currentUnitId, string currentPointId, string currentRouteNodeId, string targetSpaceId, string targetUnitId, string targetPointId, float moveSpeed)
		: this(actorId, actorType, currentSpaceId, currentUnitId, currentPointId, currentRouteNodeId, hasTemporaryRouteEdgeStart: false, default, targetSpaceId, targetUnitId, targetPointId, moveSpeed)
	{
	}

	public HomeNavigatorStartArgs(long actorId, HomeCharacterType actorType, string currentSpaceId, string currentUnitId, string currentPointId, string currentRouteNodeId, bool hasTemporaryRouteEdgeStart, HomeTemporaryRouteEdgePosition temporaryRouteEdgeStart, string targetSpaceId, string targetUnitId, string targetPointId, float moveSpeed)
	{
		ActorId = actorId;
		ActorType = actorType;
		CurrentSpaceId = currentSpaceId;
		CurrentUnitId = currentUnitId;
		CurrentPointId = currentPointId;
		CurrentRouteNodeId = currentRouteNodeId;
		HasTemporaryRouteEdgeStart = hasTemporaryRouteEdgeStart;
		TemporaryRouteEdgeStart = temporaryRouteEdgeStart;
		TargetSpaceId = targetSpaceId;
		TargetUnitId = targetUnitId;
		TargetPointId = targetPointId;
		MoveSpeed = moveSpeed;
	}
}
}
