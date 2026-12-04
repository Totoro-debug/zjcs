// Original current client handler; see current-story-npc-removal source receipt.
using Object = UnityEngine.Object;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.StoryPlayableRequests;
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using System.Threading;
using Cysharp.Threading.Tasks;
using Cysharp.Threading.Tasks.CompilerServices;
using UnityEngine;

namespace Zjcs.Official.StoryNpcRequests
{
public class StoryEntityPlayRemovePlayableHandler
{
	[StructLayout(LayoutKind.Auto)]
	[CompilerGenerated]
	private struct _003CPlay_003Ed__8 : IAsyncStateMachine
	{
		public int _003C_003E1__state;

		public AsyncUniTaskMethodBuilder _003C_003Et__builder;

		public bool isSkip;

		public StoryEntityPlayRemovePlayableHandler _003C_003E4__this;

		public List<MyEntity> entities;

		public List<StoryPlayableSelect> playables;

		public CancellationToken cancellationToken;

		private UniTask.Awaiter _003C_003Eu__1;

		private void MoveNext()
		{
			//IL_0072: Unknown result type (might be due to invalid IL or missing references)
			//IL_0077: Unknown result type (might be due to invalid IL or missing references)
			//IL_007e: Unknown result type (might be due to invalid IL or missing references)
			//IL_003a: Unknown result type (might be due to invalid IL or missing references)
			//IL_003f: Unknown result type (might be due to invalid IL or missing references)
			//IL_0042: Unknown result type (might be due to invalid IL or missing references)
			//IL_0047: Unknown result type (might be due to invalid IL or missing references)
			//IL_005b: Unknown result type (might be due to invalid IL or missing references)
			//IL_005c: Unknown result type (might be due to invalid IL or missing references)
			int num = _003C_003E1__state;
			StoryEntityPlayRemovePlayableHandler storyEntityPlayRemovePlayableHandler = _003C_003E4__this;
			try
			{
				UniTask.Awaiter val;
				if (num == 0)
				{
					val = _003C_003Eu__1;
					_003C_003Eu__1 = default;
					num = (_003C_003E1__state = -1);
					goto IL_008d;
				}
				if (!isSkip)
				{
					UniTask val2 = storyEntityPlayRemovePlayableHandler.RemoveEntitiesByPlayable(entities, playables, cancellationToken);
					val = val2.GetAwaiter();
					if (!val.IsCompleted)
					{
						num = (_003C_003E1__state = 0);
						_003C_003Eu__1 = val;
						_003C_003Et__builder.AwaitUnsafeOnCompleted<UniTask.Awaiter, _003CPlay_003Ed__8>(ref val, ref this);
						return;
					}
					goto IL_008d;
				}
				storyEntityPlayRemovePlayableHandler.RemoveEntitiesBySkip(entities);
				goto end_IL_000e;
				IL_008d:
				val.GetResult();
				end_IL_000e:;
			}
			catch (Exception exception)
			{
				_003C_003E1__state = -2;
				_003C_003Et__builder.SetException(exception);
				return;
			}
			_003C_003E1__state = -2;
			_003C_003Et__builder.SetResult();
		}

		void IAsyncStateMachine.MoveNext()
		{
			//ILSpy generated this explicit interface implementation from .override directive in MoveNext
			this.MoveNext();
		}

		[DebuggerHidden]
		private void SetStateMachine(IAsyncStateMachine stateMachine)
		{
			_003C_003Et__builder.SetStateMachine(stateMachine);
		}

		void IAsyncStateMachine.SetStateMachine(IAsyncStateMachine stateMachine)
		{
			//ILSpy generated this explicit interface implementation from .override directive in SetStateMachine
			this.SetStateMachine(stateMachine);
		}
	}

	[StructLayout(LayoutKind.Auto)]
	[CompilerGenerated]
	private struct _003CRemoveEntitiesByPlayable_003Ed__10 : IAsyncStateMachine
	{
		public int _003C_003E1__state;

		public AsyncUniTaskMethodBuilder _003C_003Et__builder;

		public List<MyEntity> entities;

		public StoryEntityPlayRemovePlayableHandler _003C_003E4__this;

		public List<StoryPlayableSelect> playables;

		public CancellationToken cancellationToken;

		private UniTask.Awaiter _003C_003Eu__1;

		private void MoveNext()
		{
			//IL_00c7: Unknown result type (might be due to invalid IL or missing references)
			//IL_00cc: Unknown result type (might be due to invalid IL or missing references)
			//IL_00d4: Unknown result type (might be due to invalid IL or missing references)
			//IL_004e: Unknown result type (might be due to invalid IL or missing references)
			//IL_006b: Unknown result type (might be due to invalid IL or missing references)
			//IL_0076: Unknown result type (might be due to invalid IL or missing references)
			//IL_008c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0091: Unknown result type (might be due to invalid IL or missing references)
			//IL_0095: Unknown result type (might be due to invalid IL or missing references)
			//IL_009a: Unknown result type (might be due to invalid IL or missing references)
			//IL_00af: Unknown result type (might be due to invalid IL or missing references)
			//IL_00b1: Unknown result type (might be due to invalid IL or missing references)
			int num = _003C_003E1__state;
			StoryEntityPlayRemovePlayableHandler storyEntityPlayRemovePlayableHandler = _003C_003E4__this;
			try
			{
				UniTask.Awaiter val;
				if (num == 0)
				{
					val = _003C_003Eu__1;
					_003C_003Eu__1 = default;
					num = (_003C_003E1__state = -1);
					goto IL_00e3;
				}
				if (entities != null)
				{
					List<UniTask> list = new List<UniTask>();
					for (int i = 0; i < entities.Count; i++)
					{
						MyEntity entity = entities[i];
						StoryPlayableSelect myPlayable = storyEntityPlayRemovePlayableHandler.GetMyPlayable(playables, i);
						list.Add(storyEntityPlayRemovePlayableHandler.RemoveEntityByPlayable(entity, myPlayable));
					}
					UniTask val2 = UniTaskExtensions.Timeout(UniTaskExtensions.AttachExternalCancellation(UniTask.WhenAll((IEnumerable<UniTask>)list), cancellationToken), TimeSpan.FromSeconds(10.0), (DelayType)0, (PlayerLoopTiming)8, (CancellationTokenSource)null);
					val = val2.GetAwaiter();
					if (!val.IsCompleted)
					{
						num = (_003C_003E1__state = 0);
						_003C_003Eu__1 = val;
						_003C_003Et__builder.AwaitUnsafeOnCompleted<UniTask.Awaiter, _003CRemoveEntitiesByPlayable_003Ed__10>(ref val, ref this);
						return;
					}
					goto IL_00e3;
				}
				goto end_IL_000e;
				IL_00e3:
				val.GetResult();
				end_IL_000e:;
			}
			catch (Exception exception)
			{
				_003C_003E1__state = -2;
				_003C_003Et__builder.SetException(exception);
				return;
			}
			_003C_003E1__state = -2;
			_003C_003Et__builder.SetResult();
		}

		void IAsyncStateMachine.MoveNext()
		{
			//ILSpy generated this explicit interface implementation from .override directive in MoveNext
			this.MoveNext();
		}

		[DebuggerHidden]
		private void SetStateMachine(IAsyncStateMachine stateMachine)
		{
			_003C_003Et__builder.SetStateMachine(stateMachine);
		}

		void IAsyncStateMachine.SetStateMachine(IAsyncStateMachine stateMachine)
		{
			//ILSpy generated this explicit interface implementation from .override directive in SetStateMachine
			this.SetStateMachine(stateMachine);
		}
	}

	[StructLayout(LayoutKind.Auto)]
	[CompilerGenerated]
	private struct _003CRemoveEntityByPlayable_003Ed__11 : IAsyncStateMachine
	{
		public int _003C_003E1__state;

		public AsyncUniTaskMethodBuilder _003C_003Et__builder;

		public StoryEntityPlayRemovePlayableHandler _003C_003E4__this;

		public StoryPlayableSelect playable;

		public MyEntity entity;

		private UniTask.Awaiter _003C_003Eu__1;

		private void MoveNext()
		{
			//IL_011f: Unknown result type (might be due to invalid IL or missing references)
			//IL_0124: Unknown result type (might be due to invalid IL or missing references)
			//IL_012b: Unknown result type (might be due to invalid IL or missing references)
			//IL_00b4: Unknown result type (might be due to invalid IL or missing references)
			//IL_00be: Expected Obj, but got Unknown
			//IL_00e6: Unknown result type (might be due to invalid IL or missing references)
			//IL_00eb: Unknown result type (might be due to invalid IL or missing references)
			//IL_00ef: Unknown result type (might be due to invalid IL or missing references)
			//IL_00f4: Unknown result type (might be due to invalid IL or missing references)
			//IL_0108: Unknown result type (might be due to invalid IL or missing references)
			//IL_0109: Unknown result type (might be due to invalid IL or missing references)
			int num = _003C_003E1__state;
			StoryEntityPlayRemovePlayableHandler storyEntityPlayRemovePlayableHandler = _003C_003E4__this;
			try
			{
				UniTask.Awaiter val;
				if (num == 0)
				{
					val = _003C_003Eu__1;
					_003C_003Eu__1 = default;
					num = (_003C_003E1__state = -1);
					goto IL_013a;
				}
				StoryEntityPlayRemovePlayableHandler storyEntityPlayRemovePlayableHandler2 = _003C_003E4__this;
				StoryPlayableSelect playable = this.playable;
				MyPlayable playPlayable;
				UniTaskCompletionSource tcs;
				if (!((Object)(object)entity == (Object)null))
				{
					if (playable == null)
					{
						storyEntityPlayRemovePlayableHandler.RemoveEntity(entity);
					}
					else
					{
						playPlayable = storyEntityPlayRemovePlayableHandler.StoryHandleProxy.PlayPlayable(playable.Load(storyEntityPlayRemovePlayableHandler.StoryHandleProxy), ((Component)entity).gameObject, null);
						if (!((Object)(object)playPlayable == (Object)null))
						{
							tcs = new UniTaskCompletionSource();
							playPlayable.OnStop += new Action<MyPlayable>(OnPlayableStop);
							UniTask task = tcs.Task;
							val = task.GetAwaiter();
							if (!val.IsCompleted)
							{
								num = (_003C_003E1__state = 0);
								_003C_003Eu__1 = val;
								_003C_003Et__builder.AwaitUnsafeOnCompleted<UniTask.Awaiter, _003CRemoveEntityByPlayable_003Ed__11>(ref val, ref this);
								return;
							}
							goto IL_013a;
						}
						storyEntityPlayRemovePlayableHandler.RemoveEntity(entity);
					}
				}
				goto end_IL_000e;
				IL_013a:
				val.GetResult();
				end_IL_000e:
				void OnPlayableStop(MyPlayable obj)
				{
					MyEntity component = obj.mySource.GetComponent<MyEntity>();
					storyEntityPlayRemovePlayableHandler2.RemoveEntity(component);
					playPlayable.OnStop -= new Action<MyPlayable>(OnPlayableStop);
					playable.UnLoad();
					tcs.TrySetResult();
				}
			}
			catch (Exception exception)
			{
				_003C_003E1__state = -2;
				_003C_003Et__builder.SetException(exception);
				return;
			}
			_003C_003E1__state = -2;
			_003C_003Et__builder.SetResult();
		}

		void IAsyncStateMachine.MoveNext()
		{
			//ILSpy generated this explicit interface implementation from .override directive in MoveNext
			this.MoveNext();
		}

		[DebuggerHidden]
		private void SetStateMachine(IAsyncStateMachine stateMachine)
		{
			_003C_003Et__builder.SetStateMachine(stateMachine);
		}

		void IAsyncStateMachine.SetStateMachine(IAsyncStateMachine stateMachine)
		{
			//ILSpy generated this explicit interface implementation from .override directive in SetStateMachine
			this.SetStateMachine(stateMachine);
		}
	}

	public IStoryHandleProxy StoryHandleProxy { get; set; }

	public IStoryNpcMapRoot MapRootManagerProxy { get; set; }

	[AsyncStateMachine(typeof(_003CPlay_003Ed__8))]
	public UniTask Play(bool isSkip, List<MyEntity> entities, List<StoryPlayableSelect> playables, CancellationToken cancellationToken)
	{
		//IL_0002: Unknown result type (might be due to invalid IL or missing references)
		//IL_0007: Unknown result type (might be due to invalid IL or missing references)
		//IL_0052: Unknown result type (might be due to invalid IL or missing references)
		_003CPlay_003Ed__8 obj = default;
		obj._003C_003Et__builder = AsyncUniTaskMethodBuilder.Create();
		obj._003C_003E4__this = this;
		obj.isSkip = isSkip;
		obj.entities = entities;
		obj.playables = playables;
		obj.cancellationToken = cancellationToken;
		obj._003C_003E1__state = -1;
		obj._003C_003Et__builder.Start<_003CPlay_003Ed__8>(ref obj);
		return obj._003C_003Et__builder.Task;
	}

	private void RemoveEntitiesBySkip(List<MyEntity> entities)
	{
		if (entities == null)
		{
			return;
		}
		foreach (MyEntity entity in entities)
		{
			RemoveEntity(entity);
		}
	}

	[AsyncStateMachine(typeof(_003CRemoveEntitiesByPlayable_003Ed__10))]
	private UniTask RemoveEntitiesByPlayable(List<MyEntity> entities, List<StoryPlayableSelect> playables, CancellationToken cancellationToken)
	{
		//IL_0002: Unknown result type (might be due to invalid IL or missing references)
		//IL_0007: Unknown result type (might be due to invalid IL or missing references)
		//IL_0049: Unknown result type (might be due to invalid IL or missing references)
		_003CRemoveEntitiesByPlayable_003Ed__10 obj = default;
		obj._003C_003Et__builder = AsyncUniTaskMethodBuilder.Create();
		obj._003C_003E4__this = this;
		obj.entities = entities;
		obj.playables = playables;
		obj.cancellationToken = cancellationToken;
		obj._003C_003E1__state = -1;
		obj._003C_003Et__builder.Start<_003CRemoveEntitiesByPlayable_003Ed__10>(ref obj);
		return obj._003C_003Et__builder.Task;
	}

	[AsyncStateMachine(typeof(_003CRemoveEntityByPlayable_003Ed__11))]
	private UniTask RemoveEntityByPlayable(MyEntity entity, StoryPlayableSelect playable)
	{
		//IL_0002: Unknown result type (might be due to invalid IL or missing references)
		//IL_0007: Unknown result type (might be due to invalid IL or missing references)
		//IL_0041: Unknown result type (might be due to invalid IL or missing references)
		_003CRemoveEntityByPlayable_003Ed__11 obj = default;
		obj._003C_003Et__builder = AsyncUniTaskMethodBuilder.Create();
		obj._003C_003E4__this = this;
		obj.entity = entity;
		obj.playable = playable;
		obj._003C_003E1__state = -1;
		obj._003C_003Et__builder.Start<_003CRemoveEntityByPlayable_003Ed__11>(ref obj);
		return obj._003C_003Et__builder.Task;
	}

	private void RemoveEntity(MyEntity entity)
	{
		if (!((Object)null == (Object)(object)entity))
		{
			if (entity.Id.ContainerId == -1)
			{
				MapRootManagerProxy.MyContainer.MyClientStoryNPCEntityHandler.RemoveClientEntity(entity.ClassId, null);
			}
			else
			{
				MapRootManagerProxy.MyContainer.MyClientEntityHandler.RemoveClientEntity(entity.Id.EntityId, null);
			}
		}
	}

	private StoryPlayableSelect GetMyPlayable(List<StoryPlayableSelect> playables, int index)
	{
		if (playables == null || index < 0 || index >= playables.Count)
		{
			return null;
		}
		return playables[index];
	}
}

}
