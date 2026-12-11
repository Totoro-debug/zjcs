// Complete selected original current source class; explicit shared-state and resource boundaries.
namespace Zjcs.Official.CharacterHonorPlayables
{
using Object=UnityEngine.Object;
using Zjcs.Official.CharacterAppearPlayables;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityViewPlayables;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryPlayableManager;
using Zjcs.Official.StorySourceFade;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.WorldPlayerInput;
using GAction=Zjcs.Official.ProfessionUI.GAction;
using System;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using System.Threading;
using Cysharp.Threading.Tasks;
using Cysharp.Threading.Tasks.CompilerServices;
using UnityEngine;

[System.Serializable]
public class ECHonorTitlePlayableProviderView : ECViewBase
{
	[StructLayout(LayoutKind.Auto)]
	[CompilerGenerated]
	private struct _003CStartGetPlayerLiteInfo_003Ed__23 : IAsyncStateMachine
	{
		public int _003C_003E1__state;

		public AsyncUniTaskVoidMethodBuilder _003C_003Et__builder;

		public ECHonorTitlePlayableProviderView _003C_003E4__this;

		public IMapActorInputTarget actorTargetData;

		public CancellationToken cancellationToken;

		private UniTask<IHonorTitleLiteInfo>.Awaiter _003C_003Eu__1;

		private void MoveNext()
		{
			int num = _003C_003E1__state;
			ECHonorTitlePlayableProviderView eCHonorTitlePlayableProviderView = _003C_003E4__this;
			try
			{
				UniTask<IHonorTitleLiteInfo>.Awaiter val;
				if (num != 0)
				{
					val = eCHonorTitlePlayableProviderView.State.GetLiteInfo(actorTargetData, cancellationToken).GetAwaiter();
					if (!val.IsCompleted)
					{
						num = (_003C_003E1__state = 0);
						_003C_003Eu__1 = val;
						_003C_003Et__builder.AwaitUnsafeOnCompleted<UniTask<IHonorTitleLiteInfo>.Awaiter, _003CStartGetPlayerLiteInfo_003Ed__23>(ref val, ref this);
						return;
					}
				}
				else
				{
					val = _003C_003Eu__1;
					_003C_003Eu__1 = default;
					num = (_003C_003E1__state = -1);
				}
				IHonorTitleLiteInfo result = val.GetResult();
				if (result != null && result.AppearanceData.HonorItemDict.TryGetValue(HonorType.Title, out var value) && eCHonorTitlePlayableProviderView.HonorTitlePlayableConfig.HonorTitlePlayables.TryGetValue(value, out var value2))
				{
					eCHonorTitlePlayableProviderView.mAssetOperationHandle = eCHonorTitlePlayableProviderView.ResourceLoader.LoadAssetByGuid<GameObject>(value2.AssetGuid);
					eCHonorTitlePlayableProviderView.HonorTitlePlayable = eCHonorTitlePlayableProviderView.mAssetOperationHandle.Result;
					eCHonorTitlePlayableProviderView.OnPlayableAssetLoaded?.Invoke();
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

	public GAction OnPlayableAssetLoaded = new GAction();

	private IHonorTitleCancellation mCancellationDisposable;

	private IProfessionAssetOperation<GameObject> mAssetOperationHandle;

	public bool IsLoaded => (Object)(object)HonorTitlePlayable != (Object)null;

	public GameObject HonorTitlePlayable { get; private set; }

	public IHonorTitleState State { get; set; }

	public HonorTitlePlayableConfig HonorTitlePlayableConfig { get; set; }

	public IProfessionImageResourceLoader ResourceLoader { get; set; }

	protected override void Load()
	{
		base.Load();
		CharacterComponentData component = GetComponent<CharacterComponentData>();
		var target = State.GetTargetData(component);
		if (target.IsPlayer)
		{
			mCancellationDisposable = State.CreateCancellation();
			UniTaskVoid val = StartGetPlayerLiteInfo(target, mCancellationDisposable.Token);
			val.Forget();
		}
	}

	protected override void Unload()
	{
		IHonorTitleCancellation val = mCancellationDisposable;
		if (val != null)
		{
			val.Dispose();
		}
		mCancellationDisposable = null;
		mAssetOperationHandle?.Dispose();
		mAssetOperationHandle = null;
		HonorTitlePlayable = null;
		base.Unload();
	}

	[AsyncStateMachine(typeof(_003CStartGetPlayerLiteInfo_003Ed__23))]
	private UniTaskVoid StartGetPlayerLiteInfo(IMapActorInputTarget actorTargetData, CancellationToken cancellationToken)
	{
		_003CStartGetPlayerLiteInfo_003Ed__23 obj = default;
		obj._003C_003Et__builder = AsyncUniTaskVoidMethodBuilder.Create();
		obj._003C_003E4__this = this;
		obj.actorTargetData = actorTargetData;
		obj.cancellationToken = cancellationToken;
		obj._003C_003E1__state = -1;
		obj._003C_003Et__builder.Start<_003CStartGetPlayerLiteInfo_003Ed__23>(ref obj);
		return obj._003C_003Et__builder.Task;
	}
}

}
