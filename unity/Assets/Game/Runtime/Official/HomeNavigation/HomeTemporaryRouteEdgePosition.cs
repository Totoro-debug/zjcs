// Current official navigation implementation; see the source manifest.
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeEntityBindings;
namespace Zjcs.Official.HomeNavigation
{
public struct HomeTemporaryRouteEdgePosition
{
	public string SpaceId;

	public string EndpointA;

	public string EndpointB;

	public Vector3 WorldPosition;

	public bool IsValid()
	{
		if (!string.IsNullOrEmpty(SpaceId) && !string.IsNullOrEmpty(EndpointA))
		{
			return !string.IsNullOrEmpty(EndpointB);
		}
		return false;
	}
}
}
