// Original map-scoped implementation; only scene/resource injection is explicit.
using Object = UnityEngine.Object;
using Zjcs.Official.EntityLoading;
using Zjcs.Official.StoryPlayableManager;
using Zjcs.Official.MapMonsterLoading;
using System;
using System.Collections.Generic;
using UnityEngine;

namespace Zjcs.Official.MapMonsterPooling
{
public class MapMonsterLoadHandler : IDisposable, IMapMonsterLoadHandler
{
	private const int kTTLSecondes = 60;

	private TTLGameObjectPoolCollection<int, Transform> mShadowPoolCollection;

	private TTLGameObjectPoolCollection<int, Transform> mMonsterPoolCollection;

	private Dictionary<int, IDisposable> mMonsterLoaderDict = new Dictionary<int, IDisposable>();

	private Dictionary<int, int> mBorrowedMonsterCountDict = new Dictionary<int, int>();

	private HashSet<int> mCacheMonsterIdSet = new HashSet<int>();

	private Transform mMonsterModelSlot;
	public Transform PoolRoot => mMonsterModelSlot;

	private IDisposable mDisposableBag;
	private readonly IMapMonsterPoolServices services;

	public MapMonsterLoadHandler(IMapMonsterPoolServices services, IEntityPoolScheduler scheduler)
	{
		this.services = services ?? throw new ArgumentNullException(nameof(services));
		mShadowPoolCollection = new TTLGameObjectPoolCollection<int, Transform>(scheduler);
		mMonsterPoolCollection = new TTLGameObjectPoolCollection<int, Transform>(scheduler);
	}

	public void Initialize()
	{
		//IL_0006: Unknown result type (might be due to invalid IL or missing references)
		//IL_000c: Expected Obj, but got Unknown
		GameObject val = new GameObject();
		((Object)val).name = "MapMonsterModelPoolRoot";
		val.transform.SetParent(services.MapRoot);
		mMonsterModelSlot = val.transform;
		if (!services.IsMapForbidLowMemoryDeal)
		{
			mDisposableBag = services.SubscribeLowMemory(OnLowMemory);
		}
	}

	public void Dispose()
	{
		mDisposableBag?.Dispose();
		int num = default;
		IDisposable disposable = default;
		foreach (KeyValuePair<int, IDisposable> item in mMonsterLoaderDict)
		{
			num = item.Key; disposable = item.Value;
			disposable.Dispose();
		}
		mMonsterLoaderDict.Clear();
		mBorrowedMonsterCountDict.Clear();
		// Explicit disposal of the two scene-owned timer subscriptions replaces
		// the container's lifetime ownership; pool/asset ordering is unchanged.
		mMonsterPoolCollection.Dispose();
		mShadowPoolCollection.Dispose();
	}

	GameObject IMapMonsterLoadHandler.BorrowMonster(int monsterId, Transform slot, bool autoActive)
	{
		TTLGameObjectPool<Transform> monsterPool = GetMonsterPool(monsterId);
		if (monsterPool == null)
		{
			return null;
		}
		GameObject val = monsterPool.BorrowGo(slot, autoActive);
		if ((Object)(object)val != (Object)null)
		{
			mBorrowedMonsterCountDict.TryGetValue(monsterId, out var value);
			mBorrowedMonsterCountDict[monsterId] = value + 1;
		}
		return val;
	}

	void IMapMonsterLoadHandler.ReturnMonster(int monsterId, GameObject go)
	{
		TTLGameObjectPool<Transform> monsterPool = GetMonsterPool(monsterId);
		if (monsterPool != null)
		{
			monsterPool.Return(go.transform);
			if (mBorrowedMonsterCountDict.TryGetValue(monsterId, out var value))
			{
				mBorrowedMonsterCountDict[monsterId] = value - 1;
			}
		}
	}

	GameObject IMapMonsterLoadHandler.BorrowShadow(GameObject prefab, Transform slot, bool autoActive)
	{
		return GetShadowPool(prefab).BorrowGo(slot, autoActive);
	}

	void IMapMonsterLoadHandler.ReturnShadow(GameObject prefab, GameObject go)
	{
		GetShadowPool(prefab).Return(go.transform);
	}

	private TTLGameObjectPool<Transform> GetMonsterPool(int monsterId)
	{
		if (!mMonsterPoolCollection.TryGetPool(monsterId, out var pool))
		{
			GameObject monsterModelPrefab = GetMonsterModelPrefab(monsterId);
			if ((Object)(object)monsterModelPrefab == (Object)null)
			{
				return null;
			}
			pool = new TTLGameObjectPool<Transform>(new GameObjectPool<Transform>(mMonsterModelSlot, mMonsterModelSlot, monsterModelPrefab), 60f);
			mMonsterPoolCollection.TryAdd(monsterId, pool);
		}
		return pool;
	}

	private GameObject GetMonsterModelPrefab(int monsterId)
	{
		MapMonsterPrefabOperation assetOperationHandle = services.LoadMonsterPrefab(monsterId);
		GameObject result = assetOperationHandle.Result;
		if ((Object)(object)result == (Object)null)
		{
			Debug.LogError("怪物的预制体为空,Id：" + monsterId);
			assetOperationHandle.Dispose();
			return null;
		}
		mMonsterLoaderDict.TryAdd(monsterId, (IDisposable)assetOperationHandle);
		return result;
	}

	private TTLGameObjectPool<Transform> GetShadowPool(GameObject prefab)
	{
		if ((Object)(object)prefab == (Object)null)
		{
			return null;
		}
		int instanceID = ((Object)prefab).GetInstanceID();
		if (!mShadowPoolCollection.TryGetPool(instanceID, out var pool))
		{
			pool = new TTLGameObjectPool<Transform>(new GameObjectPool<Transform>(mMonsterModelSlot, mMonsterModelSlot, prefab), 60f);
			mShadowPoolCollection.TryAdd(instanceID, pool);
		}
		return pool;
	}

	private void OnLowMemory()
	{
		mMonsterPoolCollection.Clear();
		mShadowPoolCollection.Clear();
		mCacheMonsterIdSet.Clear();
		int num = default;
		int num2 = default;
		foreach (KeyValuePair<int, int> item2 in mBorrowedMonsterCountDict)
		{
			num = item2.Key; num2 = item2.Value;
			int item = num;
			if (num2 <= 0)
			{
				mCacheMonsterIdSet.Add(item);
			}
		}
		IDisposable disposable = default;
		foreach (int item3 in mCacheMonsterIdSet)
		{
			if (mMonsterLoaderDict.Remove(item3, out disposable))
			{
				disposable.Dispose();
			}
		}
		mCacheMonsterIdSet.Clear();
	}
}

}
