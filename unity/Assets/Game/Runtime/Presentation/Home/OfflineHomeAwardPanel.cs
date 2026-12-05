using System;
using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.HomeCurrencyUI;
using Zjcs.Official.HomeAwardUI;
using Zjcs.Official.HomeCartWindowsUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.Map13MiniMap;

namespace Zjcs.Presentation.Home
{
    public sealed class OfflineHomeAwardPanel:IDisposable
    {
        readonly OfflineHomeCurrencyWindows windows;
        readonly IHomeAwardPanelServices services;
        readonly Func<string,string> localize;
        readonly HashSet<GameObject> roots=new HashSet<GameObject>();
        readonly OfflineHomeNativeLanguage language=new OfflineHomeNativeLanguage();
        readonly LanguageGroupConfig groups;
        bool disposed,subscribed=true;
        public bool Released=>disposed&&roots.Count==0;
        public OfflineHomeAwardPanel(OfflineHomeCurrencyWindows windows,IHomeAwardPanelServices services,Func<string,string> fallback)
        {
            this.windows=windows??throw new ArgumentNullException(nameof(windows));
            this.services=services??throw new ArgumentNullException(nameof(services));
            if(fallback==null)throw new ArgumentNullException(nameof(fallback));
            var text=Resources.Load<TextAsset>("HomeAirship/Rebate/award-panel-current-texts");
            if(!text)throw new InvalidOperationException("The original shared award text is unavailable.");
            var texts=JObject.Parse(text.text).Properties().ToDictionary(row=>row.Name,row=>(string)row.Value);
            localize=key=>texts.TryGetValue(key,out string value)?value:fallback(key);
            groups=OfflineHomeNativeLanguage.CreateGroups();
            windows.WindowClosed+=Closed;
        }
        public GameObject Show(List<AwardData> awards,IWindowOperator owner=null,string title=null)
        {
            if(disposed)throw new ObjectDisposedException(nameof(OfflineHomeAwardPanel));
            if(!services.HasPlayer)throw new InvalidOperationException("The award owner has no current player.");
            if(awards==null)throw new ArgumentNullException(nameof(awards));
            var prefab=Resources.Load<GameObject>("HomeAirship/Rebate/AwardPanel");
            if(!prefab)throw new InvalidOperationException("The original shared award panel is unavailable.");
            return windows.Popup(prefab,localize,root=>{
                roots.Add(root);Bind(root);
                foreach(var scroll in root.GetComponentsInChildren<LoopScrollRect>(true))
                    scroll.DefaultPrefabSource.InstantiatePrefab=(template,parent,world)=>
                        windows.InstantiateWindowContent(root,template,parent,world,Bind);
            },root=>root.GetComponent<AwardPanel>().Init(awards,title,true),
                owner?.Operator?owner.Operator.GetComponentInParent<Canvas>():null);
        }
        void Bind(GameObject root)
        {
            foreach(var text in root.GetComponentsInChildren<MultiLanguageTMPControler>(true)){
                text.LanguageGroupConfig=groups;text.LanguageTypeService=language;
            }
            foreach(var panel in root.GetComponentsInChildren<AwardPanel>(true))panel.AwardServices=services;
            foreach(var content in root.GetComponentsInChildren<AwardContent>(true))content.AwardServices=services;
            foreach(var item in root.GetComponentsInChildren<AwardPanelItemBase>(true))item.AwardServices=services;
        }
        void Closed(GameObject root)
        {roots.Remove(root);ReleaseSubscription();}
        void ReleaseSubscription()
        {if(Released&&subscribed){subscribed=false;windows.WindowClosed-=Closed;UnityEngine.Object.Destroy(groups);}}
        public void Dispose()
        {
            if(disposed)return;disposed=true;
            foreach(var root in roots.ToArray())windows.Close(root);
            ReleaseSubscription();
        }
    }
}
