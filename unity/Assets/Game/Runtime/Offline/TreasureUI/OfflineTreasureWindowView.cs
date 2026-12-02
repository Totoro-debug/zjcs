using System;
using TMPro;
using UnityEngine;
using Zjcs.Offline.HomeCurrencyUI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TreasurePanelUI;
using Zjcs.Official.TreasurePromoteUI;
using Zjcs.Official.TreasureSlotsUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;

namespace Zjcs.Offline.TreasureUI
{
    public sealed class OfflineTreasureWindowContext
    {
        public OfflineHomeCurrencyWindows Windows;
        public ITreasureWindowServices Window;
        public ITreasureCollectionTipServices CollectionTips;
        public ITreasureSlotsPanelServices Slots;
        public ITreasurePanelServices Lists;
        public ITreasureSetServices Sets;
        public ITreasurePieceServices Pieces;
        public IAchievementTypePanelServices Achievements;
        public Zjcs.Official.HomePetGachaUI.IHomeAchievementRedDotServices AchievementTips;
        public Zjcs.Official.HomeHudUI.IHomePlayerUiServices Player;
        public IProfessionItemIconContext Items;
        public IItemIconAttachmentManager Attachments;
        public IProfessionUpgradeBindings Common;
        public IWorldContentModerationServices Moderation;
        public IProfessionImageResourceLoader Images;
        public IProfessionSoundHost Sound;
        public TMP_FontAsset Font;
        public Func<TreasureElementTab,ITreasureElementTabServices> CreateElements;
        public Func<string,string> Localize;
        public Action<GameObject> BindNativeTree;
        public Action<AudioClip,GameObject> PostSound;
    }

    // Original whole-window ownership; its player and navigation owners are supplied by the parent scene.
    public sealed class OfflineTreasureWindowView:MonoBehaviour,IProfessionDebugUIServices
    {
        private OfflineTreasureWindowContext context;
        private OfflineTreasureSlotsAssets assets;
        private OfflineTreasurePanelBinding factory;
        private ITreasureElementTabServices elements;
        private IDisposable poolBinding,uiBinding;
        private GameObject content,scope;
        public TreasurePanel Panel=>content?content.GetComponent<TreasurePanel>():null;
        public TreasurePanelTreasureContent Collection=>content?content.GetComponent<TreasurePanelTreasureContent>():null;
        public WorldPopupWindow Window=>content?content.GetComponent<WorldPopupWindow>():null;
        public GameObject Content=>content;
        public event Action Released;

        public void Open(OfflineTreasureWindowContext value,TreasureTabType? initialTab=null,TreasureTabCatalog? catalog=null)
        {
            if(context!=null)throw new InvalidOperationException("The original treasure window is already open.");
            if(value==null||value.Windows==null||value.Window==null||value.CollectionTips==null||value.Slots==null||
                value.Lists==null||value.Sets==null||value.Pieces==null||value.Achievements==null||value.AchievementTips==null||value.Player==null||value.Items==null||
                value.Attachments==null||value.Common==null||value.Moderation==null||value.Images==null||
                value.Sound==null||!value.Font||value.CreateElements==null||value.Localize==null||
                value.BindNativeTree==null||value.PostSound==null)
                throw new ArgumentException("Bind all original treasure window owners before activation.");
            context=value;
            try
            {
                assets=UnityEngine.Resources.Load<OfflineTreasureSlotsAssets>("Treasure/NativeWindow/OfflineTreasureWindowAssets");
                var prefab=UnityEngine.Resources.Load<GameObject>("Treasure/NativeWindow/TreasurePanel");
                if(!assets||!prefab)throw new InvalidOperationException("The complete original treasure window is unavailable.");
                scope=new GameObject("Inactive treasure window injection",typeof(RectTransform));
                scope.SetActive(false);scope.transform.SetParent(transform,false);
                factory=new OfflineTreasurePanelBinding(scope.transform,value.Items,value.Window.Icons,value.Attachments,
                    value.Pieces,value.Sets,value.Lists,value.Common,Localize,()=>value.Font,value.Sound);
                poolBinding=Register(scope);
                value.Windows.WindowClosed+=OnWindowClosed;
                value.Windows.Popup(prefab,Localize,root=>
                {
                    content=root;uiBinding=Register(root);
                    value.BindNativeTree(root);
                    factory.Bind(root);
                    OfflineTreasureSlotsPanel.BindTree(root,value.Slots,assets,value.Moderation,value.Font,Localize,value.PostSound);
                    var element=root.GetComponentInChildren<TreasureElementTab>(true);
                    elements=value.CreateElements(element)??throw new InvalidOperationException("Original element services are unbound.");
                    foreach(var actor in root.GetComponentsInChildren<MonoBehaviour>(true))
                    {
                        if(actor is ITreasureWindowActor windowActor)windowActor.ConfigureWindow(value.Window);
                        if(actor is ITreasureCollectionTipActor tips)tips.ConfigureCollectionTips(value.CollectionTips);
                        if(actor is ITreasureElementTabActor page)page.ConfigureElement(elements);
                    }
                    foreach(var achievement in root.GetComponentsInChildren<AchievementPanelWithTypes>(true))achievement.Configure(value.Achievements);
                    foreach(var dot in root.GetComponentsInChildren<Zjcs.Official.HomePetGachaUI.AchievementRedDotItem>(true))dot.AchievementServices=value.AchievementTips;
                    foreach(var ui in root.GetComponentsInChildren<Zjcs.Official.HomeHudUI.HomePlayerUIBase>(true))ui.PlayerServices=value.Player;
                    foreach(var debug in root.GetComponentsInChildren<ProfessionDebugUIHandler>(true))debug.Configure(this);
                    foreach(var effect in root.GetComponentsInChildren<AkEvent>(true))effect.data.InstanceHost=value.Sound;
                    if(!Panel||!Collection||!Window)throw new InvalidOperationException("Original treasure window controllers are unbound.");
                },root=>Panel.Init(initialTab,catalog));
            }
            catch{Close();throw;}
        }

        private string Localize(string key)
        {
            foreach(var row in assets.Texts)if(row.Key==key)return row.Value;
            return context.Localize(key);
        }
        private IDisposable Register(GameObject root)=>OfflineUiBindingModule.Register(root.transform,new OfflineUiBindings
        {
            Localize=Localize,Font=()=>context.Font,Images=_=>context.Images,
            Pool=(scope,prefab,parent,keepWorld)=>factory.Instantiate(prefab,parent,keepWorld)
        });
        public bool PlayerAvailable=>context!=null&&context.Window.Icons.PlayerAvailable;
        public bool IsGameMaster=>false;
        public IProfessionImageResourceLoader Resources=>context.Images;
        public void CheckGameMaster(bool invokeByPlayer,Action<bool> completed)=>completed(false);
        public GameObject Instantiate(GameObject prefab,Transform parent)=>factory.Instantiate(prefab,parent);
        public void Close()
        {
            if(context==null)return;
            if(content)context.Windows.Close(content);else Release();
        }
        private void OnWindowClosed(GameObject root)
        {
            if(root!=content)return;
            content=null;Release();
        }
        private void Release()
        {
            if(context==null)return;
            context.Windows.WindowClosed-=OnWindowClosed;
            (elements as IDisposable)?.Dispose();elements=null;
            uiBinding?.Dispose();uiBinding=null;
            poolBinding?.Dispose();poolBinding=null;
            factory?.Dispose();factory=null;
            if(scope)Destroy(scope);scope=null;
            assets=null;context=null;
            Released?.Invoke();
        }
        private void OnDestroy(){Close();}
    }
}
