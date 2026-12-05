using System;
using UnityEngine;
using Zjcs.Offline.HomeCurrencyUI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.Progression;
using Zjcs.Official.PayRebatePageUI;
using Zjcs.Official.ProfessionUI;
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
        readonly OfflineHomePayRebateWindows content;
        GameObject main;
        CommercePayRebateIntroductionServices services;
        bool disposed;
        public bool Released=>disposed&&content.Released;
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
            if(fallback==null)throw new ArgumentNullException(nameof(fallback));
            this.message=message??throw new ArgumentNullException(nameof(message));
            content=new OfflineHomePayRebateWindows(windows,items,fallback);
            content.WindowClosed+=Closed;
        }
        public GameObject Show()
        {
            if(disposed)throw new ObjectDisposedException(nameof(OfflineHomePayRebateIntroduction));
            if(main)return main;
            services=new CommercePayRebateIntroductionServices(runtime,actors,content.AppearanceIcon,content.ShowRules,content.ShowFormula,content.ShowAppearance,
                ShowPayDetail,windows.Close,message,profile);
            main=content.Open("TopUpRebatePanel","pay-rebate-introduction-texts",root=>{
                actors.BindTree(root);sequences.BindTree(root);root.GetComponent<TopUpRebatePanel>().Bind(services);
            },root=>root.GetComponent<TopUpRebatePanel>().Init());
            return main;
        }
        public void Tick(){if(main){bool current=services.IsAvailable;}}
        void ShowPayDetail(IWindowOperator owner,long previous,long current,Vector3 target)
        {
            content.ShowPayDetail(owner,previous,current,target,subscribePointer,camera);
        }
        void Closed(GameObject root)
        {
            if(!ReferenceEquals(main,root))return;
            main=null;services.NotifyUnavailable();content.CloseAll();
        }
        public void Dispose()
        {
            if(disposed)return;disposed=true;services?.NotifyUnavailable();
            content.Dispose();
        }
    }
}
