using System;


namespace UnityEngine.UI
{

public abstract class LoopScrollRectMulti : LoopScrollRectBase
{
	public LoopScrollMultiPrefabSource DefaultPrefabSource;

	[NonSerialized]
	[HideInInspector]
	public LoopScrollMultiDataSource dataSource;

	[NonSerialized] public Func<GameObject, Transform, bool, GameObject> InstantiatePrefab;

	public LoopScrollMultiPrefabSource PrefabSource
	{
		set
		{
			if (prefabSource != value)
			{
				prefabSource = value;
				value.Prefabs = ((value.Prefabs == null) ? DefaultPrefabSource.Prefabs : value.Prefabs);
				value.Init(((Component)this).transform, OnGetPrefabIdxByItemIdx, InstantiatePrefab);
			}
		}
	}

	public override LoopScrollPrefabSource prefabSource
	{
		get
		{
			if (mPrefabSource == null)
			{
				mPrefabSource = DefaultPrefabSource;
				DefaultPrefabSource.Init(((Component)this).transform, OnGetPrefabIdxByItemIdx, InstantiatePrefab);
			}
			return mPrefabSource;
		}
	}

	public event Func<int, int> OnGetPrefabIdxByItemIdx;

	protected override void ProvideData(Transform transform, int index)
	{
		dataSource?.ProvideData(transform, GetFinalIndex(index));
	}

	public int GetPrefabIdxByItemIdx(int itemIdx)
	{
		if (OnGetPrefabIdxByItemIdx == null)
		{
			return 0;
		}
		return OnGetPrefabIdxByItemIdx(GetFinalIndex(itemIdx));
	}

	protected override RectTransform GetFromTempPool(int itemIdx)
	{
		Transform transform = prefabSource.GetObject(GetFinalIndex(itemIdx)).transform;
		RectTransform val = (RectTransform)(object)((transform is RectTransform) ? transform : null);
		((Component)val).transform.SetParent((Transform)(object)m_Content, false);
		((Component)val).gameObject.SetActive(true);
		ProvideData((Transform)(object)val, itemIdx);
		return val;
	}

	protected override void ReturnToTempPool(bool fromStart, int count)
	{
		if (fromStart)
		{
			for (int num = count - 1; num >= 0; num--)
			{
				prefabSource.ReturnObject(((Transform)m_Content).GetChild(num), GetFinalIndex(itemTypeStart + num));
			}
			return;
		}
		int num2 = ((Transform)m_Content).childCount - count;
		for (int num3 = ((Transform)m_Content).childCount - 1; num3 >= num2; num3--)
		{
			prefabSource.ReturnObject(((Transform)m_Content).GetChild(num3), GetFinalIndex(itemTypeStart + num3));
		}
	}

	protected override void ClearTempPool()
	{
	}
}

}
