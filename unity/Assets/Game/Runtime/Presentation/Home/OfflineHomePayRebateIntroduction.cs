using System;
using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Offline.Commerce;
using Zjcs.Offline.HomeCurrencyUI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;
using Zjcs.Official.ItemDetailUI;
using Zjcs.Official.PayInfoTableUI;
using Zjcs.Official.PayRebate;
using Zjcs.Official.PayRebatePageUI;
using Zjcs.Official.PayRebateUI;
using Zjcs.Official.PayRebatePayDetailUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Presentation.Commerce;

namespace Zjcs.Presentation.Home
{
    // One real scene/profile owner composes the original introduction and all
    // its children. Character/animation and the shared window host stay owned
    // by the caller until this owner and its actual roots have been released.
    public sealed class OfflineHomePayRebateIntroduction:IDisposable
    {
        readonly CommerceFeatureRuntime runtime;
        readonly OfflineMainlineProgressSession profile;
        readonly OfflinePartnerActorUiRuntime actors;
        readonly OfflineNativePlayerSequenceBindings sequences;
        readonly OfflineHomeCurrencyWindows windows;
        readonly Func<Action<Vector2>,IDisposable> subscribePointer;
        readonly Camera camera;
        readonly Action<string> message;
        readonly Func<string,string> fallback;
        readonly OfflineProfessionImageCatalog itemImages;
        readonly OfflineNativeItemDetailWindows itemWindows;
        readonly OfflineNativeItemDetails itemDetails;
        readonly OfflinePayInfoTableData table=new OfflinePayInfoTableData();
        readonly OfflineCashRebateRules rules=OfflineCashRebateRules.LoadDefault();
        readonly HashSet<GameObject> roots=new HashSet<GameObject>();
        GameObject main;
        CommercePayRebateIntroductionServices services;
        bool disposed,subscribed=true;
        public bool Released=>disposed&&roots.Count==0&&itemWindows.Count==0;
        public GameObject Main=>main;

        public OfflineHomePayRebateIntroduction(CommerceFeatureRuntime runtime,OfflineMainlineProgressSession profile,
            OfflinePartnerActorUiRuntime actors,OfflineNativePlayerSequenceBindings sequences,OfflineHomeCurrencyWindows windows,
            IProfessionItemIconContext items,Func<Action<Vector2>,IDisposable> subscribePointer,Camera camera,
            Func<string,string> fallback,Action<string> message)
        {
            this.runtime=runtime&&runtime.OwnsProfile(profile)?runtime:throw new ArgumentException("Bind the actual open commerce/profile pair.",nameof(runtime));
            this.profile=profile;this.actors=actors??throw new ArgumentNullException(nameof(actors));
            if(!actors.OwnsProfile(profile))throw new ArgumentException("Use the same actual appearance profile.",nameof(actors));
            this.sequences=sequences??throw new ArgumentNullException(nameof(sequences));
            this.windows=windows??throw new ArgumentNullException(nameof(windows));
            this.subscribePointer=subscribePointer??throw new ArgumentNullException(nameof(subscribePointer));
            this.camera=camera?camera:throw new ArgumentNullException(nameof(camera));
            this.fallback=fallback??throw new ArgumentNullException(nameof(fallback));this.message=message??throw new ArgumentNullException(nameof(message));
            itemImages=Resources.Load<OfflineProfessionImageCatalog>("HomeAirship/Rebate/RebateItemImages");
            if(!itemImages)throw new InvalidOperationException("Original rebate item images are unavailable.");
            itemWindows=new OfflineNativeItemDetailWindows(windows);
            try{
                itemDetails=new OfflineNativeItemDetails("HomeAirship/Rebate/rebate-item-details",items,
                    new OfflineProfessionImageResourceLoader(itemImages),itemWindows.Instantiate,windows.Close,fallback);
            }
            catch{itemWindows.Dispose();throw;}
            windows.WindowClosed+=Closed;itemWindows.Changed+=ReleaseSubscription;
        }
        public GameObject Show()
        {
            if(disposed)throw new ObjectDisposedException(nameof(OfflineHomePayRebateIntroduction));
            if(main)return main;
            services=new CommercePayRebateIntroductionServices(runtime,actors,AppearanceIcon,ShowRules,ShowFormula,ShowAppearance,
                ShowPayDetail,windows.Close,message,profile);
            main=Open("TopUpRebatePanel","pay-rebate-introduction-texts",root=>{
                actors.BindTree(root);sequences.BindTree(root);root.GetComponent<TopUpRebatePanel>().Bind(services);
            },root=>root.GetComponent<TopUpRebatePanel>().Init());
            return main;
        }
        public void Tick(){if(main){bool current=services.IsAvailable;}}
        Sprite AppearanceIcon(int id)
        {
            string path=itemDetails.Detail(id).Info.Icon;
            return itemImages.Entries.Single(row=>row.Path=="Assets/Image/"+path).Asset as Sprite;
        }
        Func<string,string> Texts(string resource)
        {
            var asset=Resources.Load<TextAsset>("HomeAirship/Rebate/"+resource);
            if(!asset)throw new InvalidOperationException("Original rebate texts are unavailable: "+resource);
            var texts=JObject.Parse(asset.text).Properties().ToDictionary(row=>row.Name,row=>(string)row.Value);
            if(resource=="pay-rebate-introduction-texts"){
                const string rule="pay_top_up_rebate_write_to_player";
                texts[rule]="【单机返利规则】\n本存档成功的模拟现金订单持续累计充值积分，购买代金券计入，消费代金券不重复累计；历史账号额为0。返利按累计应得奖励扣除已领取部分后补领，新增消费可再次补领，限定幻装仅发放一次。介绍页永久保留，有未领取差额时显示领取入口。\n\n【原始活动说明】\n"+texts[rule];
            }
            return key=>texts.TryGetValue(key,out string text)?text:fallback(key);
        }
        GameObject Open(string prefab,string texts,Action<GameObject> bind,Action<GameObject> initialize,IWindowOperator owner=null,bool noMask=false)
        {
            if(disposed)throw new ObjectDisposedException(nameof(OfflineHomePayRebateIntroduction));
            var original=Resources.Load<GameObject>("HomeAirship/Rebate/"+prefab);
            if(!original)throw new InvalidOperationException("Original rebate window is unavailable: "+prefab);
            Action<GameObject> inject=root=>{roots.Add(root);bind(root);};
            var stacking=owner?.Operator?owner.Operator.GetComponentInParent<Canvas>():null;
            return noMask?windows.PopupWithoutMask(original,Texts(texts),inject,initialize,stacking)
                :windows.Popup(original,Texts(texts),inject,initialize,stacking);
        }
        void ShowRules(IWindowOperator owner)
        {
            Open("PayInfoTable/PayInfoTableDialog","pay-info-table-texts",root=>root.GetComponent<PayInfoTableDialog>().Bind(table,
                (template,parent)=>windows.InstantiateWindowContent(root,template,parent,false,_=>{})),
                root=>root.GetComponent<PayInfoTableDialog>().Init("PayVoucherRule",new List<string>{"ui_voucher_table_column1","ui_voucher_table_column2"},table.Rows(true)),owner);
        }
        void ShowFormula(IWindowOperator owner,long cash)
        {
            Open("TopUpRebateFormulaDialog","pay-rebate-formula-texts",root=>root.GetComponent<TopUpRebateFormulaDialog>().Bind(rules.CurrentFormula),
                root=>root.GetComponent<TopUpRebateFormulaDialog>().Init(cash),owner);
        }
        void ShowAppearance(IWindowOperator owner,int id)
        {
            if(!itemWindows.TryOpen(itemDetails,id,owner,0,null))throw new InvalidOperationException("The original rebate item detail has an unbound source: "+id);
        }
        void ShowPayDetail(IWindowOperator owner,long previous,long current,Vector3 target)
        {
            Open("TopUpRebatePayDetailDialog","pay-rebate-pay-detail-texts",root=>root.GetComponent<TopUpRebatePayDetailDialog>().Bind(subscribePointer,windows.Close,camera),
                root=>root.GetComponent<TopUpRebatePayDetailDialog>().Init(previous,current,target),owner,true);
        }
        void Closed(GameObject root)
        {
            if(!roots.Remove(root))return;
            if(ReferenceEquals(main,root)){
                main=null;services.NotifyUnavailable();
                foreach(var child in roots.ToArray())windows.Close(child);
                itemWindows.CloseAll();
            }
            ReleaseSubscription();
        }
        void ReleaseSubscription()
        {
            if(!Released||!subscribed)return;
            subscribed=false;windows.WindowClosed-=Closed;itemWindows.Changed-=ReleaseSubscription;
        }
        public void Dispose()
        {
            if(disposed)return;disposed=true;services?.NotifyUnavailable();
            foreach(var root in roots.ToArray())windows.Close(root);
            itemWindows.Dispose();ReleaseSubscription();
        }
    }
}
