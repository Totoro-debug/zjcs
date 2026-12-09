// Migrated current source; see map10-native-window-bindings-source-manifest.json.
namespace Zjcs.Official.WindowOperations
{
using System;
using System.Threading;
using System.Threading.Tasks.Sources;
using Cysharp.Threading.Tasks;

public static class PopupWindowOperationExtensions
{
	private class PopupWindowOperationTaskSource : IUniTaskSource<PopupWindowOperation>, IUniTaskSource, IValueTaskSource, IValueTaskSource<PopupWindowOperation>, ITaskPoolNode<PopupWindowOperationTaskSource>
	{
		private static readonly Action<object> sOnCancellationRequestedCallback = OnCancellationRequested;

		private static TaskPool<PopupWindowOperationTaskSource> sPool;

		private UniTaskCompletionSourceCore<PopupWindowOperation> mCore;

		private CancellationToken mCancellationToken;

		private CancellationTokenRegistration mCancellationTokenRegistration;

		private IDisposable mOnAfterDoneCompleteEventDisposable;

		private PopupWindowOperationTaskSource mNextNode;

		private PopupWindowOperation mPopupWindowOperation;

		private readonly Action<PopupWindowOperationResult> mOnPopupWindowOperationCompletedCallback;

		ref PopupWindowOperationTaskSource ITaskPoolNode<PopupWindowOperationTaskSource>.NextNode => ref mNextNode;

		public static IUniTaskSource<PopupWindowOperation> Create(PopupWindowOperation popupWindowOperation, CancellationToken cancellationToken, out short token)
		{
			if (cancellationToken.IsCancellationRequested)
			{
				return (IUniTaskSource<PopupWindowOperation>)(object)AutoResetUniTaskCompletionSource<PopupWindowOperation>.CreateFromCanceled(cancellationToken, out token);
			}
			if (popupWindowOperation.IsDone)
			{
				return (IUniTaskSource<PopupWindowOperation>)(object)AutoResetUniTaskCompletionSource<PopupWindowOperation>.CreateFromResult(popupWindowOperation, out token);
			}
			PopupWindowOperationTaskSource popupWindowOperationTaskSource = default;
			if (!sPool.TryPop(out popupWindowOperationTaskSource))
			{
				popupWindowOperationTaskSource = new PopupWindowOperationTaskSource();
			}
			popupWindowOperationTaskSource.mPopupWindowOperation = popupWindowOperation;
			popupWindowOperationTaskSource.mCancellationToken = cancellationToken;
			if (cancellationToken.CanBeCanceled)
			{
				popupWindowOperationTaskSource.mCancellationTokenRegistration = CancellationTokenExtensions.RegisterWithoutCaptureExecutionContext(popupWindowOperationTaskSource.mCancellationToken, sOnCancellationRequestedCallback, (object)popupWindowOperationTaskSource);
			}
			popupWindowOperationTaskSource.mOnAfterDoneCompleteEventDisposable = popupWindowOperation.OnAfterDoneComplete.Subscribe(popupWindowOperationTaskSource.mOnPopupWindowOperationCompletedCallback);
			token = popupWindowOperationTaskSource.mCore.Version;
			return popupWindowOperationTaskSource;
		}

		private PopupWindowOperationTaskSource()
		{
			mOnPopupWindowOperationCompletedCallback = OnPopupWindowOperationCompleted;
		}

		private static void OnCancellationRequested(object state)
		{
			PopupWindowOperationTaskSource popupWindowOperationTaskSource = (PopupWindowOperationTaskSource)state;
			popupWindowOperationTaskSource.mOnAfterDoneCompleteEventDisposable?.Dispose();
			popupWindowOperationTaskSource.mOnAfterDoneCompleteEventDisposable = null;
			popupWindowOperationTaskSource.mCore.TrySetCanceled(popupWindowOperationTaskSource.mCancellationToken);
		}

		private void OnPopupWindowOperationCompleted(PopupWindowOperationResult result)
		{
			mOnAfterDoneCompleteEventDisposable?.Dispose();
			mOnAfterDoneCompleteEventDisposable = null;
			switch (result)
			{
			case PopupWindowOperationResult.Success:
				mCore.TrySetResult(mPopupWindowOperation);
				break;
			case PopupWindowOperationResult.Fail:
				mCore.TrySetException((Exception)new PopupWindowException());
				break;
			case PopupWindowOperationResult.Cacnel:
				mCore.TrySetException((Exception)new PopupWindowCancelException());
				break;
			}
		}

		UniTaskStatus IUniTaskSource.GetStatus(short token)
		{
			//IL_0007: Unknown result type (might be due to invalid IL or missing references)
			return mCore.GetStatus(token);
		}

		void IUniTaskSource.OnCompleted(Action<object> continuation, object state, short token)
		{
			mCore.OnCompleted(continuation, state, token);
		}

		UniTaskStatus IUniTaskSource.UnsafeGetStatus()
		{
			//IL_0006: Unknown result type (might be due to invalid IL or missing references)
			return mCore.UnsafeGetStatus();
		}

		private bool TryReturn()
		{
			mOnAfterDoneCompleteEventDisposable?.Dispose();
			mOnAfterDoneCompleteEventDisposable = null;
			mPopupWindowOperation = null;
			mCore.Reset();
			mCancellationTokenRegistration.Dispose();
			mCancellationTokenRegistration = default;
			mCancellationToken = default;
			return sPool.TryPush(this);
		}

		PopupWindowOperation IUniTaskSource<PopupWindowOperation>.GetResult(short token)
		{
			try
			{
				return mCore.GetResult(token);
			}
			finally
			{
				TryReturn();
			}
		}

		void IUniTaskSource.GetResult(short token)
		{
			try
			{
				mCore.GetResult(token);
			}
			finally
			{
				TryReturn();
			}
		}
	}

	public static UniTask<PopupWindowOperation> ToUniTask(this PopupWindowOperation popupWindowOperation, CancellationToken cancellationToken = default(CancellationToken))
	{
		//IL_000a: Unknown result type (might be due to invalid IL or missing references)
		short token;
		return new UniTask<PopupWindowOperation>(PopupWindowOperationTaskSource.Create(popupWindowOperation, cancellationToken, out token), token);
	}
}

}
