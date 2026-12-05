// Complete current original class; see player-bubble-manager receipt.
namespace Zjcs.Official.ProfessionUI
{
using Object=UnityEngine.Object;
using Zjcs.Official.ProfessionUI;
using System;
using System.Collections.Generic;
using UnityEngine;

public sealed class GameObjectTypeSetPools<TKey, TVal> where TVal : Component, IGameObjectPoolItem
{
	private Func<Transform, TKey, bool, GameObject> mCreateFunc;

	private Func<TKey, Transform> mGoSlotGetFunc;

	private Func<TKey, GameObject> mGoGetFunc;

	private Func<TKey, string> mSelectPoolFunc;

	private Transform mRootNode;

	private readonly Dictionary<string, GameObjectPool<TVal>> mPoolsDict = new Dictionary<string, GameObjectPool<TVal>>();

	private GameObjectTypeSetPools(Transform rootSlot, Func<TKey, string> selectPoolFunc)
	{
		mRootNode = rootSlot;
		mSelectPoolFunc = selectPoolFunc ?? ((Func<TKey, string>)((TKey key) => key.ToString()));
	}

	public GameObjectTypeSetPools(Transform rootSlot, Func<Transform, TKey, bool, GameObject> createFunc, Func<TKey, string> selectPoolFunc = null)
		: this(rootSlot, selectPoolFunc)
	{
		mCreateFunc = createFunc;
	}

	public GameObjectTypeSetPools(Transform rootSlot, Func<TKey, Transform> slotGetFunc, Func<TKey, GameObject> goGetFunc, Func<TKey, string> selectPoolFunc = null)
		: this(rootSlot, selectPoolFunc)
	{
		mGoSlotGetFunc = slotGetFunc;
		mGoGetFunc = goGetFunc;
	}

	public GameObjectTypeSetPools(Transform rootSlot, Func<TKey, GameObject> goGetFunc, Func<TKey, string> selectPoolFunc = null)
		: this(rootSlot, (Func<TKey, Transform>)null, goGetFunc, selectPoolFunc)
	{
	}

	public GameObjectPool<TVal> GetPoolByType(TKey key)
	{
		string text = mSelectPoolFunc(key);
		if (!mPoolsDict.TryGetValue(text, out var value))
		{
			if (mGoGetFunc != null)
			{
				GameObject goPrefab = mGoGetFunc(key);
				value = new GameObjectPool<TVal>(mRootNode, (Transform slot, GameObject _, bool autoActive) =>
				{
					if ((Object)(object)slot == (Object)null && mGoSlotGetFunc != null)
					{
						slot = mGoSlotGetFunc(key);
					}
					return GameObjectPoolBase<TVal>.DefaulCreateFunc(mRootNode, slot, goPrefab, autoActive);
				});
			}
			else
			{
				value = new GameObjectPool<TVal>(mRootNode, (Transform slot, GameObject _, bool autoActive) => mCreateFunc(slot, key, autoActive), text);
			}
			mPoolsDict.Add(text, value);
		}
		return value;
	}

	public void Release()
	{
		foreach (KeyValuePair<string, GameObjectPool<TVal>> item in mPoolsDict)
		{
			item.Value.Release();
		}
	}
}
}
