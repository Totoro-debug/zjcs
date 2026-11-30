// Current official timed-behaviour rules; see the source manifest.
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeUI;
using Zjcs.Official.HomeEnvironmentTime;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeActorSchedule
{
[Serializable]
public class AssetGuidProxy<T> where T : Object
{
	[SerializeField]
	private string mAssetGuid;

	public string AssetGuid => mAssetGuid;

	public bool IsValid => !string.IsNullOrEmpty(mAssetGuid);
}
}
