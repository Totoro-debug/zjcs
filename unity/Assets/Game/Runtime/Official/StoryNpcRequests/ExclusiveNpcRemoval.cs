// Original current cfg-removal callback and cleanup bodies.
using System;
using System.Collections.Generic;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;
using Object = UnityEngine.Object;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.StoryPlayableRequests;
namespace Zjcs.Official.StoryNpcRequests
{
[Serializable] public sealed class StoryEntityPlayablePair
{
    public int EntityClassId;
    public StoryPlayableSelect StoryPlayableSelect;
}
public sealed class ExclusiveNpcRemoval
{
    public IStoryNpcMapRoot MapRootManagerProxy;
    public IStoryHandleProxy mStoryHandleProxy;
    public Func<bool> HasMap;
    public List<StoryEntityPlayablePair> RemoveEntities;
    public float PlayableDura = -1f;
    private List<MyPlayable> mEntityPlayables;
    private List<MyEntity> mAllEntities;
    private int mRemoveEntityCount;
    public async UniTask Play(CancellationToken token)
    {
        if (!HasMap() || !MapRootManagerProxy.MyContainer) return;
        PlayPlayables();
        int count = RemoveEntities?.Count ?? 0;
        await UniTask.WaitUntil(() => mRemoveEntityCount >= count, (PlayerLoopTiming)8, token)
            .Timeout(TimeSpan.FromSeconds(10), (DelayType)0, (PlayerLoopTiming)8);
    }
public void OnEnd()
	{
		if (mEntityPlayables != null)
		{
			foreach (MyPlayable mEntityPlayable in mEntityPlayables)
			{
				if ((Object)null != (Object)(object)mEntityPlayable)
				{
					mEntityPlayable.OnStop -= new Action<MyPlayable>(OnPlayableStop);
				}
			}
		}
		CleanAllEntities(isSkip: false);
		foreach (StoryEntityPlayablePair removeEntity in RemoveEntities)
		{
			removeEntity.StoryPlayableSelect.UnLoad();
		}
	}

private void PlayPlayables()
	{
		if (RemoveEntities == null)
		{
			return;
		}
		mEntityPlayables = new List<MyPlayable>();
		mAllEntities = new List<MyEntity>();
		mRemoveEntityCount = 0;
		foreach (StoryEntityPlayablePair removeEntity in RemoveEntities)
		{
			MyEntity myEntity = FindExistEntity(removeEntity.EntityClassId);
			MyPlayable myPlayable = null;
			if ((Object)null == (Object)(object)myEntity)
			{
				myPlayable = null;
				OnRemoveEntityComplete();
			}
			else
			{
				mAllEntities.Add(myEntity);
				myPlayable = mStoryHandleProxy.PlayPlayable(removeEntity.StoryPlayableSelect.Load(mStoryHandleProxy), ((Component)myEntity).gameObject, null);
				if ((Object)null == (Object)(object)myPlayable)
				{
					MapRootManagerProxy.MyContainer.MyClientStoryNPCEntityHandler.RemoveClientEntity(removeEntity.EntityClassId, OnRemoveEntityComplete);
				}
				else
				{
					if (PlayableDura > 0f)
					{
						myPlayable.SetAutoStopCountDown(PlayableDura);
					}
					myPlayable.OnStop += new Action<MyPlayable>(OnPlayableStop);
				}
			}
			mEntityPlayables.Add(myPlayable);
		}
	}

private void OnRemoveEntityComplete()
	{
		mRemoveEntityCount++;
	}

private void OnPlayableStop(MyPlayable playable)
	{
		MyEntity component = playable.mySource.GetComponent<MyEntity>();
		MapRootManagerProxy.MyContainer.MyClientStoryNPCEntityHandler.RemoveClientEntity(component.ClassId, OnRemoveEntityComplete);
	}

private void CleanPlayables()
	{
		if (mEntityPlayables == null)
		{
			return;
		}
		foreach (MyPlayable mEntityPlayable in mEntityPlayables)
		{
			if ((Object)null != (Object)(object)mEntityPlayable)
			{
				mEntityPlayable.OnStop -= new Action<MyPlayable>(OnPlayableStop);
				mEntityPlayable.Stop(immediate: true);
			}
		}
		mEntityPlayables = null;
	}

private void CleanAllEntities(bool isSkip)
	{
		if (isSkip && mAllEntities == null)
		{
			mAllEntities = new List<MyEntity>();
			foreach (StoryEntityPlayablePair removeEntity in RemoveEntities)
			{
				MyEntity myEntity = FindExistEntity(removeEntity.EntityClassId);
				if ((Object)null != (Object)(object)myEntity)
				{
					mAllEntities.Add(myEntity);
				}
			}
		}
		if (mAllEntities == null)
		{
			return;
		}
		foreach (MyEntity mAllEntity in mAllEntities)
		{
			if ((Object)null != (Object)(object)mAllEntity)
			{
				MapRootManagerProxy.MyContainer.MyClientStoryNPCEntityHandler.RemoveClientEntity(mAllEntity.ClassId, null);
			}
		}
		mAllEntities = null;
	}

public void CleanWhileStoryAllEnd()
	{
		CleanPlayables();
	}

private MyEntity FindExistEntity(int entityClassId)
	{
		if (!HasMap())
		{
			return null;
		}
		return MapRootManagerProxy.MyContainer.MyClientStoryNPCEntityHandler.GetClientEntity(entityClassId);
	}
}
}
