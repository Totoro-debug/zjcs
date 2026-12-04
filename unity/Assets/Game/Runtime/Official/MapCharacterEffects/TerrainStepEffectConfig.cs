// Complete selected original client source; see current map-character-effects receipt.
using Object = UnityEngine.Object;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.EntityMapViews;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.StoryPlayableManager;
using Zjcs.Official.CombatAppearance;
using Zjcs.Official.World.NativeTerrain.Common;
using IMyEntityStartPostEventReceiver = Zjcs.Official.EntityLifecycle.IMyEntityStartPostEventReceiver;
using IMyEntityRemovePreEventReceiver = Zjcs.Official.EntityLifecycle.IMyEntityRemovePreEventReceiver;
using System;
using System.Collections.Generic;
using UnityEngine;

namespace Zjcs.Official.MapCharacterEffects
{
public class TerrainStepEffectConfig : ScriptableObject, IDisposable
{
	[Serializable]
	public class EffectData
	{
		public AssetGuidProxy<GameObject> VerticalEffect;

		public AssetGuidProxy<GameObject> HorizonalEffect;
	}

	[SerializeField]
	private MonoDictionary<int, EffectData> mEffects;

	private readonly Dictionary<string, IProfessionAssetOperation<GameObject>> mHandleCache = new Dictionary<string, IProfessionAssetOperation<GameObject>>();

	public GameObject GetEffect(IProfessionImageResourceLoader loader, int key, Vector2 dir)
	{
		if (loader == null || mEffects == null || !mEffects.TryGetValue(key, out var value) || value == null)
		{
			return null;
		}
		if (dir == Vector2.up || dir == Vector2.down)
		{
			return Resolve(loader, value.VerticalEffect);
		}
		return Resolve(loader, value.HorizonalEffect);
	}

	private GameObject Resolve(IProfessionImageResourceLoader loader, AssetGuidProxy<GameObject> proxy)
	{
		if (proxy == null || !proxy.IsValid)
		{
			return null;
		}
		string assetGuid = proxy.AssetGuid;
		if (!mHandleCache.TryGetValue(assetGuid, out var value))
		{
			value = loader.LoadAssetByGuid<GameObject>(assetGuid);
			mHandleCache[assetGuid] = value;
		}
		return value?.Result;
	}

	public void Dispose()
	{
		foreach (IProfessionAssetOperation<GameObject> value in mHandleCache.Values)
		{
			value?.Dispose();
		}
		mHandleCache.Clear();
	}
}
}
