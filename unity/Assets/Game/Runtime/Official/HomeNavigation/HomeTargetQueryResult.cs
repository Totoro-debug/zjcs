// Current official navigation implementation; see the source manifest.
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeEntityBindings;
namespace Zjcs.Official.HomeNavigation
{
public struct HomeTargetQueryResult
{
	public string PointId;

	public string SpaceId;

	public string UnitId;

	public AssetGuidProxy<ScriptableObject> ActionGraphProxy;
}
}
