// Selected original home-skin configuration; see its source receipt.
using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Official.HomeEntityBindings;
using Zjcs.Official.HomeEnvironmentTime;
namespace Zjcs.Official.HomeSkinConfiguration
{
[Serializable]
public class RandomRewardLeavePrefabConfig
{
	public int SkinId;

	public Zjcs.Official.ProfessionUI.MonoDictionary<int, List<AssetGuidProxy<GameObject>>> WeatherPrefabsProxyDict;
}
}
