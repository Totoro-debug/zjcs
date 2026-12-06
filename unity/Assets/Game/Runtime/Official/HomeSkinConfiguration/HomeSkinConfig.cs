// Selected original home-skin configuration; see its source receipt.
using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Official.HomeEntityBindings;
using Zjcs.Official.HomeEnvironmentTime;
namespace Zjcs.Official.HomeSkinConfiguration
{
public class HomeSkinConfig : ScriptableObject
{
	[SerializeField]
	private List<RandomRewardLeavePrefabConfig> mLeavePrefabConfigs;

	[SerializeField]
	private Vector2Int mPhotoSize;

	[SerializeField]
	private string mEditSkinBehaviour;

	[SerializeField]
	private Zjcs.Official.ProfessionUI.MonoDictionary<int, int> mWeatherMoonIndexDict;

	[SerializeField]
	private int mEternalNightWeatherId;

	[SerializeField]
	private HomeDayTime mEternalNightTime;

	public Vector2Int PhotoSize
	{
		get
		{
			return mPhotoSize;
		}
	}

	public string EditSkinBehaviour => mEditSkinBehaviour;

	public int EternalNightWeatherId => mEternalNightWeatherId;

	public HomeDayTime EternalNightTime => mEternalNightTime;

	public bool IsEternalNightSkin(int skinId)
	{
		return skinId == mEternalNightWeatherId;
	}

	public bool TryGetMoonIndex(int skinId, out int moonIndex)
	{
		return mWeatherMoonIndexDict.TryGetValue(skinId, out moonIndex);
	}

	public AssetGuidProxy<GameObject> GetLeavePrefab(int skinId, int weatherId, int index)
	{
		List<AssetGuidProxy<GameObject>> prefabsProxy = GetPrefabsProxy(skinId, weatherId);
		if (prefabsProxy == null)
		{
			return null;
		}
		if (index < prefabsProxy.Count)
		{
			return prefabsProxy[index];
		}
		return null;
	}

	private List<AssetGuidProxy<GameObject>> GetPrefabsProxy(int skinId, int weatherId)
	{
		foreach (RandomRewardLeavePrefabConfig mLeavePrefabConfig in mLeavePrefabConfigs)
		{
			List<AssetGuidProxy<GameObject>> value;
			if (mLeavePrefabConfig.SkinId == skinId)
			{
				return mLeavePrefabConfig.WeatherPrefabsProxyDict.TryGetValue(weatherId, out value) ? value : mLeavePrefabConfig.WeatherPrefabsProxyDict.First().Value;
			}
		}
		return mLeavePrefabConfigs.First().WeatherPrefabsProxyDict.First().Value;
	}
}
}
