using System;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Official.WorldUI;

namespace Zjcs.Official.PayRebateUI
{
    // The local host supplies the real destination/player and durable transaction.
    // A failed transaction reports its native system message and leaves this window open.
    public interface IPayRebateConfirmServices
    {
        CultureTextArg DestinationName { get; }
        string PlayerName { get; }
        bool TryTakePayRebate();
        void Close(GameObject window);
        void UpdatePayRebateData();
    }

    // Selected PayRebateConfirmTakeDialog; original serialized fields and notify order.
    public sealed class PayRebateConfirmTakeDialog : MonoBehaviour
    {
        [SerializeField] WorldMultiLanguageText mPlanesNameTxt;
        [SerializeField] WorldMultiLanguageText mPlayerNameTxt;
        [SerializeField] WorldMultiLanguageText mConfirmNotifyTxt;
        [SerializeField] Button mConfirmBtn;
        [SerializeField] WorldStateSwitcher<bool> mCanTakeStateSwitcher;
        [SerializeField] int mNotifySeconds;
        CancellationTokenSource mNotifyToken;
        IPayRebateConfirmServices services;
        bool taking, taken;

        // Bind while the native root is inactive, before its first OnEnable.
        public void Bind(IPayRebateConfirmServices value)
        {
            if (isActiveAndEnabled) throw new InvalidOperationException("Bind the inactive rebate window before showing it.");
            services = value ?? throw new ArgumentNullException(nameof(value));
        }

        void Awake() => mConfirmBtn.onClick.AddListener(OnConfirmBtnClick);

        public void OnEnable()
        {
            if (services == null) throw new InvalidOperationException("The native rebate confirmation requires its local services.");
            taking = taken = false;
            StartNotifyTask();
            CultureTextArg name = services.DestinationName;
            mPlanesNameTxt.SetKey(name.KeyOrText, name.Args);
            mPlayerNameTxt.SetKey("{0}", services.PlayerName);
        }

        public void OnDisable() => StopNotifyTask();

        void OnDestroy()
        {
            StopNotifyTask();
            if (mConfirmBtn != null) mConfirmBtn.onClick.RemoveListener(OnConfirmBtnClick);
        }

        void StopNotifyTask()
        {
            if (mNotifyToken == null) return;
            mNotifyToken.Cancel();
            mNotifyToken.Dispose();
            mNotifyToken = null;
        }

        void StartNotifyTask()
        {
            StopNotifyTask();
            mNotifyToken = new CancellationTokenSource();
            DoNotifyTask(mNotifyToken.Token).Forget();
        }

        async UniTask DoNotifyTask(CancellationToken token)
        {
            try
            {
                mCanTakeStateSwitcher.SetState(false);
                for (int i = 0; i < mNotifySeconds; i++)
                {
                    mConfirmNotifyTxt.Format(CultureNumberArg.Compact(mNotifySeconds - i));
                    // Preserve the native scaled one-second waits and player-loop phase.
                    // Unlike the decompiled task, honor its lifetime token on close/reopen.
                    await UniTask.WaitForSeconds(1, false, (PlayerLoopTiming)8, token);
                }
                token.ThrowIfCancellationRequested();
                mCanTakeStateSwitcher.SetState(true);
            }
            catch (OperationCanceledException) when (token.IsCancellationRequested) { }
        }

        void OnConfirmBtnClick()
        {
            if (!isActiveAndEnabled || !mCanTakeStateSwitcher.State || taking || taken) return;
            taking = true;
            try
            {
                if (!services.TryTakePayRebate()) return;
                taken = true;
                CompleteTake(services).Forget();
            }
            finally { taking = false; }
        }

        async UniTaskVoid CompleteTake(IPayRebateConfirmServices confirmedServices)
        {
            // The original RPC completes after the button's event dispatch.
            // A local disk transaction is synchronous; keep the completion
            // boundary so native click sounds/other listeners run before close.
            await UniTask.Yield(PlayerLoopTiming.LastPostLateUpdate);
            if (this && isActiveAndEnabled && ReferenceEquals(services, confirmedServices))
                confirmedServices.Close(gameObject);
            confirmedServices.UpdatePayRebateData();
        }
    }
}
