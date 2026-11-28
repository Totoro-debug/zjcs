using System;
using System.Collections.Generic;


namespace UnityEngine.UI
{

[Serializable]
public class LoopScrollMultiPrefabSource : LoopScrollPrefabSource
{
	public List<GameObject> Prefabs;

	protected Transform mPoolRoot;

	protected Func<GameObject, Transform, bool, GameObject> mInstantiatePrefab;

	protected List<Stack<GameObject>> mGameObjectPools;

	protected Func<int, int> mOnGetPrefabIdxByItemIdx;

	public virtual void Init(Transform root, Func<int, int> onGetPrefabIdxByItemIdx, Func<GameObject, Transform, bool, GameObject> instantiatePrefab)
	{
		mInstantiatePrefab = instantiatePrefab;
		mOnGetPrefabIdxByItemIdx = onGetPrefabIdxByItemIdx;
		int count = Prefabs.Count;
		if (count > 0)
		{
			mGameObjectPools = new List<Stack<GameObject>>(count);
			for (int i = 0; i < count; i++)
			{
				if ((Object)(object)Prefabs[i] == (Object)null)
				{
					mGameObjectPools.Add(null);
				}
				else
				{
					mGameObjectPools.Add(new Stack<GameObject>());
				}
			}
		}
		GameObject val = new GameObject("Pool", new Type[1] { typeof(RectTransform) });
		val.transform.SetParent(root);
		mPoolRoot = val.transform;
		mPoolRoot.localPosition = Vector3.zero;
		mPoolRoot.localScale = Vector3.one;
		val.SetActive(false);
	}

	protected virtual int GetPrefabIdxByItemIdx(int itemIdx)
	{
		if (mOnGetPrefabIdxByItemIdx == null)
		{
			return 0;
		}
		return mOnGetPrefabIdxByItemIdx(itemIdx);
	}

	public virtual Transform GetPoolRoot()
	{
		return mPoolRoot;
	}

	public virtual GameObject GetObject(int itemIdx)
	{
		int prefabIdxByItemIdx = GetPrefabIdxByItemIdx(itemIdx);
		if ((Object)(object)Prefabs[prefabIdxByItemIdx] == (Object)null || mGameObjectPools == null || mGameObjectPools[prefabIdxByItemIdx] == null)
		{
			Debug.LogError((object)$"LoopScrollMultiPrefabSource;找不到第{prefabIdxByItemIdx}种节点");
			return null;
		}
		if (mGameObjectPools[prefabIdxByItemIdx].Count > 0)
		{
			return mGameObjectPools[prefabIdxByItemIdx].Pop();
		}
		return (mInstantiatePrefab != null ? mInstantiatePrefab(Prefabs[prefabIdxByItemIdx], mPoolRoot, false) : Object.Instantiate(Prefabs[prefabIdxByItemIdx], mPoolRoot, false));
	}

	public virtual void ReturnObject(Transform trans, int itemIdx)
	{
		int prefabIdxByItemIdx = GetPrefabIdxByItemIdx(itemIdx);
		if ((Object)(object)Prefabs[prefabIdxByItemIdx] == (Object)null || mGameObjectPools == null || mGameObjectPools[prefabIdxByItemIdx] == null)
		{
			Debug.LogError((object)$"LoopScrollMultiPrefabSource;找不到第{prefabIdxByItemIdx}种节点");
			return;
		}
		GameObject gameObject = ((Component)trans).gameObject;
		gameObject.SetActive(false);
		trans.SetParent(mPoolRoot, false);
		mGameObjectPools[prefabIdxByItemIdx].Push(gameObject);
	}
}

}
