using System;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.Progression;
using Zjcs.Official.PayRebatePageUI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Presentation.Commerce
{
    public sealed class CommercePayRebateIntroductionServices : CommercePayRebatePageServices, IPayRebateIntroductionServices
    {
        readonly Action<IWindowOperator,long,long,Vector3> payDetail;
        readonly Action<string> message;
        public CommercePayRebateIntroductionServices(CommerceFeatureRuntime runtime,OfflinePartnerActorUiRuntime actors,
            Func<int,Sprite> icon,Action<IWindowOperator> popupRules,Action<IWindowOperator,long> popupFormula,
            Action<IWindowOperator,int> popupAppearance,Action<IWindowOperator,long,long,Vector3> payDetail,
            Action<GameObject> close,Action<string> message,OfflineMainlineProgressSession profile)
            :base(runtime,actors,icon,popupRules,popupFormula,popupAppearance,close,profile)
        {
            this.payDetail=payDetail??throw new ArgumentNullException(nameof(payDetail));
            this.message=message??throw new ArgumentNullException(nameof(message));
        }
        public IDisposable ReadAccountStatistics(Action<long,long> ready)
        {
            RequireCurrent();if(ready==null)throw new ArgumentNullException(nameof(ready));
            var request=new Request();Read(request.Token,ready).Forget();return request;
        }
        async UniTaskVoid Read(CancellationToken token,Action<long,long> ready)
        {
            try{
                // Preserve the original RPC completion boundary: Init writes
                // alpha zero after InitWrapper invokes OnEnableAndInited.
                await UniTask.Yield(PlayerLoopTiming.LastPostLateUpdate,token);
                if(token.IsCancellationRequested||!IsAvailable)return;
                RefreshSavedData();ready(0,CashRechargeValue);
            }
            catch(OperationCanceledException) when(token.IsCancellationRequested){}
            catch(Exception error){if(!token.IsCancellationRequested&&IsAvailable)message(error.Message);}
        }
        public void PopupPayDetail(IWindowOperator owner,long previous,long current,Vector3 targetPoint)
        {RequireCurrent();payDetail(owner,previous,current,targetPoint);}
        sealed class Request:IDisposable
        {
            readonly CancellationTokenSource source=new CancellationTokenSource();bool disposed;
            internal CancellationToken Token=>source.Token;
            public void Dispose(){if(disposed)return;disposed=true;source.Cancel();source.Dispose();}
        }
    }
}
