using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Offline.Commerce;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.Progression;
using Zjcs.Official.PayRebatePageUI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Presentation.Commerce
{
    public sealed class CommercePayRebateTakeServices : CommercePayRebatePageServices, IPayRebateTakeServices
    {
        readonly Action<IWindowOperator> popupConfirm;
        readonly Func<IWindowOperator,PayRebateAward,GameObject> popupAward;
        readonly List<Func<PayRebateAward,bool>> awards=new List<Func<PayRebateAward,bool>>();
        public CommercePayRebateTakeServices(CommerceFeatureRuntime runtime,
            OfflinePartnerActorUiRuntime actors,Func<int,Sprite> icon,
            Action<IWindowOperator> popupRules,Action<IWindowOperator,long> popupFormula,
            Action<IWindowOperator,int> popupAppearance,Action<IWindowOperator> popupConfirm,
            Func<IWindowOperator,PayRebateAward,GameObject> popupAward,Action<GameObject> close,
            OfflineMainlineProgressSession profile)
            :base(runtime,actors,icon,popupRules,popupFormula,popupAppearance,close,profile)
        {
            this.popupConfirm=popupConfirm??throw new ArgumentNullException(nameof(popupConfirm));
            this.popupAward=popupAward??throw new ArgumentNullException(nameof(popupAward));
        }
        public long ClaimedVoucherValue{get{RequireCurrent();return runtime.ClaimedRebateVoucherValue;}}
        public void PopupConfirmation(IWindowOperator owner){RequireCurrent();popupConfirm(owner);}
        public GameObject PopupAward(IWindowOperator owner,PayRebateAward award){RequireCurrent();return popupAward(owner,award);}
        public IDisposable SubscribeAwards(Func<PayRebateAward,bool> handler)
        {
            if(handler==null)throw new ArgumentNullException(nameof(handler));
            awards.Add(handler);return new Subscription(()=>awards.Remove(handler));
        }
        public event Action<GameObject> WindowClosed;
        public void NotifyWindowClosed(GameObject window)=>WindowClosed?.Invoke(window);
        public void NotifyAward(CommerceTransactionResult result)
        {
            if (!IsAvailable || result == null || result.Code != CommerceTransactionCode.Applied) return;
            var award = new PayRebateAward(result.Rewards);
            foreach (var handler in awards.ToArray()) if (awards.Contains(handler) && handler(award)) break;
        }
        sealed class Subscription : IDisposable
        {
            Action release; internal Subscription(Action release) { this.release = release; }
            public void Dispose() { var action = release; release = null; action?.Invoke(); }
        }
    }
}
