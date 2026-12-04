// Original current client body; see current-entity-story-operations source receipt.
using Object = UnityEngine.Object;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityWorldStages;
using Zjcs.Official.EntityStageOperations;
using Zjcs.Official.EntityLifecycle;
using System;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using System.Threading;
using Cysharp.Threading.Tasks;
using Cysharp.Threading.Tasks.CompilerServices;
using UnityEngine;


namespace Zjcs.Official.EntityStoryOperations
{
public abstract class ECWorldStageInteractionOperationStoryBase : ECWorldStageInteractionOperationBase
{
	[StructLayout(LayoutKind.Auto)]
	[CompilerGenerated]
	private struct _003CAsyncPlay_003Ed__13 : IAsyncStateMachine
	{
		public int _003C_003E1__state;

		public AsyncUniTaskMethodBuilder _003C_003Et__builder;

		public ECWorldStageInteractionOperationStoryBase _003C_003E4__this;

		public CancellationToken token;

		private ECViewEntityData _003CecEnt_003E5__2;

		private UniTask.Awaiter _003C_003Eu__1;

		private void MoveNext()
		{
			//IL_00f9: Unknown result type (might be due to invalid IL or missing references)
			//IL_00fe: Unknown result type (might be due to invalid IL or missing references)
			//IL_0106: Unknown result type (might be due to invalid IL or missing references)
			//IL_00bb: Unknown result type (might be due to invalid IL or missing references)
			//IL_00c0: Unknown result type (might be due to invalid IL or missing references)
			//IL_00c4: Unknown result type (might be due to invalid IL or missing references)
			//IL_00c9: Unknown result type (might be due to invalid IL or missing references)
			//IL_00de: Unknown result type (might be due to invalid IL or missing references)
			//IL_00e0: Unknown result type (might be due to invalid IL or missing references)
			int num = _003C_003E1__state;
			ECWorldStageInteractionOperationStoryBase eCWorldStageInteractionOperationStoryBase = _003C_003E4__this;
			try
			{
				IEntityStoryDataHub dataHub = default;
				StoryNationShopParam storyParam = default;
				if (num != 0)
				{
					_003CecEnt_003E5__2 = WorldStageOperationServices.State(eCWorldStageInteractionOperationStoryBase.mECWorldStageStateData).Entity;
					dataHub = eCWorldStageInteractionOperationStoryBase.mMapRootMgr.CreateDataHub();
					dataHub.SupplyMapClassId(eCWorldStageInteractionOperationStoryBase.mMapRootMgr.CurrentMapClassId);
					storyParam = null;
					IEntityStoryExtraData component = _003CecEnt_003E5__2.GetComponent<IEntityStoryExtraData>();
					if (component != null && component.TryGetShopLevelGroupId(out var value))
					{
						storyParam = new StoryNationShopParam
						{
							ShopId = value
						};
					}
					eCWorldStageInteractionOperationStoryBase.mClickHookDisposable = eCWorldStageInteractionOperationStoryBase.mMapRootMgr.SubscribeHookMapInput(_003CecEnt_003E5__2.Id);
				}
				try
				{
					UniTask.Awaiter val2;
					if (num != 0)
					{
						UniTask val = eCWorldStageInteractionOperationStoryBase.AsyncPlaySub(_003CecEnt_003E5__2, eCWorldStageInteractionOperationStoryBase.mNpcTalkScenario, dataHub, eCWorldStageInteractionOperationStoryBase.OnStoryInit, eCWorldStageInteractionOperationStoryBase.mServiceProvider, token, storyParam);
						val2 = val.GetAwaiter();
						if (!val2.IsCompleted)
						{
							num = (_003C_003E1__state = 0);
							_003C_003Eu__1 = val2;
							_003C_003Et__builder.AwaitUnsafeOnCompleted<UniTask.Awaiter, _003CAsyncPlay_003Ed__13>(ref val2, ref this);
							return;
						}
					}
					else
					{
						val2 = _003C_003Eu__1;
						_003C_003Eu__1 = default;
						num = (_003C_003E1__state = -1);
					}
					val2.GetResult();
				}
				catch (Exception exception)
				{
					eCWorldStageInteractionOperationStoryBase.DisposeClickHook();
					UnityEngine.Debug.LogException(exception);
				}
				eCWorldStageInteractionOperationStoryBase.mTokenSource = null;
				eCWorldStageInteractionOperationStoryBase.OnStoryEnd();
			}
			catch (Exception exception2)
			{
				_003C_003E1__state = -2;
				_003CecEnt_003E5__2 = null;
				_003C_003Et__builder.SetException(exception2);
				return;
			}
			_003C_003E1__state = -2;
			_003CecEnt_003E5__2 = null;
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

	[SerializeField]
	private MapTalkScenario mNpcTalkScenario;

	private bool mPlayed;

	private IEntityStoryFocus mIEntityStoryFocus;

	protected ECWorldStageStateData mECWorldStageStateData;

	protected IServiceProvider mServiceProvider;

	protected IEntityStoryMapRoot mMapRootMgr;

	private IEntityStoryPerformance mPerformanceEntityProxy;

	private CancellationTokenSource mTokenSource;

	private IDisposable mClickHookDisposable;

	public override bool DoOper(IServiceProvider serviceProvider, ECWorldStageStateData worldStageComponent)
	{
		if (worldStageComponent == null)
		{
			return false;
		}
		mServiceProvider = serviceProvider;
		mMapRootMgr = (IEntityStoryMapRoot)serviceProvider.GetService(typeof(IEntityStoryMapRoot));
		mPerformanceEntityProxy = (IEntityStoryPerformance)serviceProvider.GetService(typeof(IEntityStoryPerformance));
		mECWorldStageStateData = worldStageComponent;
		DoPlay();
		return true;
	}

	public override bool ExistOperation<T>()
	{
		return OperationIsThis<T>();
	}

	protected virtual void OnStoryEnd()
	{
		DisposeClickHook();
		RemoveFocus();
		mPlayed = false;
	}

	private void DoPlay()
	{
		//IL_0036: Unknown result type (might be due to invalid IL or missing references)
		if (!mPlayed && mECWorldStageStateData != null)
		{
			StopUniTask();
			mPlayed = true;
			mTokenSource = new CancellationTokenSource();
			UniTaskExtensions.Forget(AsyncPlay(mTokenSource.Token));
		}
	}

	[AsyncStateMachine(typeof(_003CAsyncPlay_003Ed__13))]
	private UniTask AsyncPlay(CancellationToken token)
	{
		//IL_0002: Unknown result type (might be due to invalid IL or missing references)
		//IL_0007: Unknown result type (might be due to invalid IL or missing references)
		//IL_0039: Unknown result type (might be due to invalid IL or missing references)
		_003CAsyncPlay_003Ed__13 obj = default;
		obj._003C_003Et__builder = AsyncUniTaskMethodBuilder.Create();
		obj._003C_003E4__this = this;
		obj.token = token;
		obj._003C_003E1__state = -1;
		obj._003C_003Et__builder.Start<_003CAsyncPlay_003Ed__13>(ref obj);
		return obj._003C_003Et__builder.Task;
	}

	protected virtual UniTask AsyncPlaySub(ECViewEntityData entity, MapTalkScenario talkScenario, IEntityStoryDataHub dataHub, Action initAction, IServiceProvider provider, CancellationToken token, IStoryInputParams storyParam = null, IDialogInitiator initiator = null)
	{
		//IL_0014: Unknown result type (might be due to invalid IL or missing references)
		return ((IEntityStoryPlayback)provider.GetService(typeof(IEntityStoryPlayback))).Play(entity, talkScenario, dataHub, initAction, provider, token, storyParam, initiator);
	}

	private void OnStoryInit()
	{
		DisposeClickHook();
		SetFocus();
	}

	private void DisposeClickHook()
	{
		mClickHookDisposable?.Dispose();
		mClickHookDisposable = null;
	}

	private void SetFocus()
	{
		ECViewEntityData entity = WorldStageOperationServices.State(mECWorldStageStateData).Entity;
		MyEntity myEntity = mMapRootMgr.MyContainer.GetEntity(entity.Id);
		if ((Object)(object)myEntity == (Object)null)
		{
			myEntity = mPerformanceEntityProxy.FindMyEntityByEcEntity(entity);
			if ((Object)(object)myEntity == (Object)null)
			{
				UnityEngine.Debug.LogError("Official playable diagnostic");
				return;
			}
		}
		mIEntityStoryFocus = mPerformanceEntityProxy.GetFocusView(myEntity);
		if (mIEntityStoryFocus != null)
		{
			mIEntityStoryFocus.SetEntityFocusPlayer();
		}
	}

	private void RemoveFocus()
	{
		if (mIEntityStoryFocus != null)
		{
			mIEntityStoryFocus.RemoveEntityFocusPlayer();
		}
	}

	public override void Release()
	{
		DisposeClickHook();
		StopUniTask();
		base.Release();
	}

	private void StopUniTask()
	{
		if (mTokenSource != null)
		{
			mTokenSource.Cancel();
			mTokenSource.Dispose();
			mTokenSource = null;
		}
	}
}

}
