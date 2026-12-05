// Complete current original class and compiler async machine; see source receipt.
namespace Zjcs.Official.CharacterAppearPlayables
{
using Zjcs.Official.EntityViewPlayables;
using SplashStatus=Zjcs.Official.World.Map13EntityFadeHandlers.SplashStatus;
using Awaiter=Cysharp.Threading.Tasks.UniTask.Awaiter;
using System;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using System.Threading;
using Cysharp.Threading.Tasks;
using Cysharp.Threading.Tasks.CompilerServices;
using UnityEngine;

[Serializable]
public class ECCharacterAppearPlayableHandler : ECPlayableBaseHandler
{
	[StructLayout(LayoutKind.Auto)]
	[CompilerGenerated]
	private struct _003CPlayAppearPlayable_003Ed__7 : IAsyncStateMachine
	{
		public int _003C_003E1__state;

		public AsyncUniTaskVoidMethodBuilder _003C_003Et__builder;

		public ECCharacterAppearPlayableHandler _003C_003E4__this;

		public CancellationToken cancellationToken;

		private Awaiter _003C_003Eu__1;

		private void MoveNext()
		{
			int num = _003C_003E1__state;
			ECCharacterAppearPlayableHandler eCCharacterAppearPlayableHandler = _003C_003E4__this;
			try
			{
				Awaiter val2;
				if (num != 0)
				{
					eCCharacterAppearPlayableHandler.mECPlayableSupporterView.EntityFadeAnimationSupporter.ImmediateFadeOut(hasEvent: false);
					UniTask val = UniTask.WaitUntil((Func<bool>)(() => eCCharacterAppearPlayableHandler.Scene.LoadingPanel.SplashStatus >= SplashStatus.Hide), (PlayerLoopTiming)8, cancellationToken, false);
					val2 = val.GetAwaiter();
					if (!val2.IsCompleted)
					{
						num = (_003C_003E1__state = 0);
						_003C_003Eu__1 = val2;
						_003C_003Et__builder.AwaitUnsafeOnCompleted<Awaiter, _003CPlayAppearPlayable_003Ed__7>(ref val2, ref this);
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
				eCCharacterAppearPlayableHandler.mECPlayableSupporterView.EntityFadeAnimationSupporter.ImmediateFadeIn(hasEvent: false);
				eCCharacterAppearPlayableHandler.mECPlayableSupporterView.PlayPlayable(eCCharacterAppearPlayableHandler.mAppearPlayable, eCCharacterAppearPlayableHandler.mECPlayableSupporterView.Source, eCCharacterAppearPlayableHandler.mECPlayableSupporterView.Source);
				eCCharacterAppearPlayableHandler.ClearToken();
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

	[SerializeField]
	private GameObject mAppearPlayable;

	private bool mIsPlayed;

	private CancellationTokenSource mCancellationTokenSource;

    private ICharacterAppearScene Scene { get; set; }

	public override void Init(IECPlayableSupporter ecPlayableSupporterView, IServiceProvider serviceProvider)
	{
		base.Init(ecPlayableSupporterView, serviceProvider);
        Scene=(ICharacterAppearScene)ServiceProvider.GetService(typeof(ICharacterAppearScene))??throw new InvalidOperationException("Bind the original character appearance scene.");
		mIsPlayed = false;
	}

	public override void Visible()
	{
		base.Visible();
		ICharacterAppearState component = mECPlayableSupporterView.GetComponent<ICharacterAppearState>();
		if (component.PlayerId == Scene.MainPlayerId && (!component.IsWorldCharacter || !component.IsAppearPlayableBlocked()) && !mIsPlayed)
		{
			mIsPlayed = true;
			mCancellationTokenSource = new CancellationTokenSource();
			UniTaskVoid val = PlayAppearPlayable(mCancellationTokenSource.Token);
			val.Forget();
		}
	}

	public override void Invisible()
	{
		ClearToken();
		base.Invisible();
	}

	public override void Release()
	{
		ClearToken();
		base.Release();
	}

	[AsyncStateMachine(typeof(_003CPlayAppearPlayable_003Ed__7))]
	private UniTaskVoid PlayAppearPlayable(CancellationToken cancellationToken)
	{
		_003CPlayAppearPlayable_003Ed__7 obj = default;
		obj._003C_003Et__builder = AsyncUniTaskVoidMethodBuilder.Create();
		obj._003C_003E4__this = this;
		obj.cancellationToken = cancellationToken;
		obj._003C_003E1__state = -1;
		obj._003C_003Et__builder.Start<_003CPlayAppearPlayable_003Ed__7>(ref obj);
		return obj._003C_003Et__builder.Task;
	}

	private void ClearToken()
	{
		if (mCancellationTokenSource != null)
		{
			mCancellationTokenSource.Cancel();
			mCancellationTokenSource.Dispose();
			mCancellationTokenSource = null;
		}
	}
}
}
