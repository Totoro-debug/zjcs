using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Offline.Commerce;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;
using Zjcs.Official.PayRebate;
using Zjcs.Official.PayRebatePageUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeLabelUI.Framework;

namespace Zjcs.Presentation.Commerce
{
    // The introduction and take page share one actual profile/appearance
    // boundary. Reopening even the same save invalidates the captured session.
    public abstract class CommercePayRebatePageServices : IPayRebatePageServices
    {
        protected readonly CommerceFeatureRuntime runtime;
        readonly OfflinePartnerActorUiRuntime actors;
        readonly OfflineCashRebateRules rules;
        readonly Func<int,Sprite> icon;
        readonly Action<IWindowOperator> popupRules;
        readonly Action<IWindowOperator,long> popupFormula;
        readonly Action<IWindowOperator,int> popupAppearance;
        readonly Action<GameObject> close;
        readonly long playerId;
        readonly OfflineCommerceSession session;
        bool available=true;

        protected CommercePayRebatePageServices(CommerceFeatureRuntime runtime,OfflinePartnerActorUiRuntime actors,
            Func<int,Sprite> icon,Action<IWindowOperator> popupRules,Action<IWindowOperator,long> popupFormula,
            Action<IWindowOperator,int> popupAppearance,Action<GameObject> close,OfflineMainlineProgressSession profile)
        {
            this.runtime=runtime&&runtime.IsOpen?runtime:throw new ArgumentException("Open the selected profile first.",nameof(runtime));
            this.actors=actors??throw new ArgumentNullException(nameof(actors));
            if(!runtime.OwnsProfile(profile)||!actors.OwnsProfile(profile))
                throw new ArgumentException("Bind commerce and appearance to the same actual profile.",nameof(profile));
            session=runtime.Session;
            this.icon=icon??throw new ArgumentNullException(nameof(icon));
            this.popupRules=popupRules??throw new ArgumentNullException(nameof(popupRules));
            this.popupFormula=popupFormula??throw new ArgumentNullException(nameof(popupFormula));
            this.popupAppearance=popupAppearance??throw new ArgumentNullException(nameof(popupAppearance));
            this.close=close??throw new ArgumentNullException(nameof(close));
            rules=OfflineCashRebateRules.LoadDefault();playerId=actors.PlayerAppearance.MainPlayer.Id;
        }
        public int Profession{get{RequireCurrent();return runtime.ProfessionId;}}
        public long CashRechargeValue{get{RequireCurrent();return runtime.CurrentCashRechargeValue;}}
        public ECurrencyType Currency=>ECurrencyType.CNY;
        public IReadOnlyList<TopUpRebateSetting> Bands=>rules.Bands;
        public int CurrencyStarRatio=>1;
        public long PlayerId=>playerId;
        public Sex Sex=>actors.PlayerAppearance.MainPlayer.Sex;
        public AppearanceData AppearanceData=>actors.PlayerAppearance.MainPlayer.AppearanceData as AppearanceData
            ??throw new InvalidOperationException("The selected profile appearance is unavailable.");
        public int GetProfessionsSerial(int profession)=>actors.PlayerAppearance.GetBaseProfession(profession);
        public long GetTick()=>DateTime.UtcNow.Ticks;
        public event Action<AppearanceData> AppearanceSkinChanged;
        public event Action<SkinType,PayRebateAppearanceUpdateType,int> AppendAppearanceChanged;
        public event Action Unavailable;
        public int AppearanceItemId(Sex sex)=>rules.AppearanceItemId(sex);
        public bool HasAppearance(int itemId)=>rules.HasAppearance(itemId);
        public Sprite AppearanceIcon(int itemId)=>icon(itemId)??throw new InvalidOperationException("The selected native rebate appearance icon is unavailable: "+itemId);
        public void RefreshSavedData()
        {
            RequireCurrent();
            if(!session.Advance(DateTime.Now))throw new InvalidOperationException("返利存档刷新失败，请重试。");
            if(actors.PlayerAppearance is OfflineProfessionAppearanceBindings projection)projection.Refresh(AppearanceOperateSource.Normal);
            AppearanceSkinChanged?.Invoke(AppearanceData);
        }
        public void PopupVoucherRuleTable(IWindowOperator owner){RequireCurrent();popupRules(owner);}
        public void PopupFormula(IWindowOperator owner,long starValue){RequireCurrent();popupFormula(owner,starValue);}
        public void PopupAppearanceItem(IWindowOperator owner,int itemId){RequireCurrent();popupAppearance(owner,itemId);}
        public void Close(GameObject window)=>close(window);
        public void NotifyUnavailable(){if(!available)return;available=false;Unavailable?.Invoke();}
        public bool IsAvailable{
            get{
                if(available&&(!runtime||!runtime.IsOpen||!ReferenceEquals(runtime.Session,session)))NotifyUnavailable();
                return available;
            }
        }
        protected void RequireCurrent(){if(!IsAvailable)throw new InvalidOperationException("存档已切换，请重新打开返利页面。");}
    }
}
