using System;
using System.Collections.Generic;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;

namespace Zjcs.Official.World.Map13MiniMap
{
using Object=UnityEngine.Object;
using EcEntityIdentifier=Zjcs.Official.StoryPlayables.EcEntityIdentifier;
using Zjcs.Official.World.NativeTerrain.Common;
using Zjcs.Official.World.NativeMap13Labels;
public class MiniMapMarkPoolHandler : MiniMapMarkPool<MiniMapMarkUIBase>
{
	private CancellationTokenSource mCancellationTokenSource = new CancellationTokenSource();

	private Dictionary<string, GameObject> mMarkPrefabDict = new Dictionary<string, GameObject>();

	private MiniMapSpawnDisposableBag mDisposableBag;
	private bool released;

	private MiniMapSpawnContext Context { get; }

	public MiniMapMarkPoolHandler(Transform defaultSlot, MiniMapSpawnContext context)
	{
		//IL_0034: Unknown result type (might be due to invalid IL or missing references)
		Context = context;
		mDisposableBag = default;
	}

	public void Release()
	{
		released = true;
		StopClearPool();
		mMarkPrefabDict.Clear();
		Clear();
		mDisposableBag.Dispose();
	}

	public MiniMapMarkUIBase Borrow(int entityClassId, string markPath, Transform slot)
	{
		return base.Borrow(markPath, slot);
	}

	public void BorrowAsync(string markPath, Transform slot,
		Action<string, Transform, Action<MiniMapMarkUIBase>> create, Action<MiniMapMarkUIBase> complete)
	{
		var pooled = TakeAvailable(markPath);
		if (pooled != null)
		{
			Complete(pooled);
			return;
		}
		create(markPath, slot, Complete);

		void Complete(MiniMapMarkUIBase mark)
		{
			if (!mark)
				return;
			if (released)
			{
				mark.gameObject.SetActive(false);
				Object.Destroy(mark.gameObject);
				return;
			}
			complete(PrepareBorrow(markPath, mark));
		}
	}

	protected override MiniMapMarkUIBase CreateMark(string markPath, Transform slot)
	{
		if (!mMarkPrefabDict.TryGetValue(markPath, out var value))
		{
			value = MiniMapSpawnDisposable.AddTo(Context.LoadMarkPrefab(markPath), ref mDisposableBag).Result;
			if ((Object)(object)value == (Object)null)
			{
				return null;
			}
			mMarkPrefabDict[markPath] = value;
		}
		return Context.InstantiateMark(value, slot, false).GetComponent<MiniMapMarkUIBase>();
	}

	public void Return(MiniMapMarkUIBase markUi)
	{
		base.Return(markUi.MarkAssetPath, markUi);
	}

	protected override GameObject GetRoot(MiniMapMarkUIBase markUi) => markUi ? markUi.gameObject : null;

	protected override void OnBorrow(MiniMapMarkUIBase markUi, string path)
	{
		markUi.OnGameObjectPoolReset();
		markUi.gameObject.SetActive(true);
		markUi.MarkAssetPath = path;
	}

	protected override void OnReturn(MiniMapMarkUIBase markUi)
	{
		if (markUi) markUi.OnGameObjectPoolClear();
	}

	public void StopClearPool()
	{
		if (mCancellationTokenSource != null)
		{
			mCancellationTokenSource.Cancel();
			mCancellationTokenSource.Dispose();
			mCancellationTokenSource = null;
		}
	}

	public void DelayClearPool(float delayS)
	{
		//IL_0018: Unknown result type (might be due to invalid IL or missing references)
		mCancellationTokenSource = new CancellationTokenSource();
		UniTaskExtensions.Forget(DoLelayDestroYield(delayS, mCancellationTokenSource.Token));
	}

private async UniTask DoLelayDestroYield(float delayS, CancellationToken cancellationToken)
    {
        await UniTask.WaitForSeconds(delayS, false, (PlayerLoopTiming)8, cancellationToken, false);
        Clear();
        mCancellationTokenSource = null;
    }
}

}
