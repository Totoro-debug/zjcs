using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEngine;
using UnityEngine.UI;
using N=Zjcs.Official.NpcAdventureUI;
using P=Zjcs.Official.ProfessionUI;
using O=Zjcs.Offline.NpcAdventureUI;
using W=Zjcs.Official.WorldUI;
using Object=UnityEngine.Object;

public sealed class CurrentNpcSelectionItemFlowRunner : MonoBehaviour
{
    public Action<string> Completed;
    int errors;
    void OnEnable()=>Application.logMessageReceived+=Observe;
    void OnDisable()=>Application.logMessageReceived-=Observe;
    void Observe(string message,string stack,LogType type)
    { if(type==LogType.Error || type==LogType.Exception || type==LogType.Assert)errors++; }
    static void Require(bool value,string reason)
    { if(!value)throw new InvalidOperationException("Current native NPC item: "+reason); }
    static T Field<T>(object owner,string name)=>(T)owner.GetType().GetField(name,BindingFlags.Instance|BindingFlags.NonPublic).GetValue(owner);
    sealed class Player : P.IProfessionItemPlayer,P.IProfessionSkillIconPlayer,N.INpcSelectionSkillPlayer
    {
        public event Action<P.IProfessionItemData,long,object> OnItemCountUpdate;
        public event Action<P.IProfessionItemData,int,int> OnSkillRankUp;
        public event Action<P.IProfessionItemData,int,int> OnSkillRankDown;
        public event Action<Dictionary<int,int>,Dictionary<int,int>> OnSkillRankUpBatch;
        public event Action<int,int> OnSkillSkillEquiped;
        public event Action<N.Profession,N.Profession> OnProfessionChange;
        public event Action<int,N.ItemType,int,ulong,ulong> OnSkillUpdate;
        public event Action<N.Profession> OnProfessionPromote;
        public event Action<int,N.ItemType,int,int> OnSkillExchange;
        public event Action<N.EquipPos,ulong,ulong> OnEquipUpdate;
        public int Subscribers => new Delegate[]{OnItemCountUpdate,OnSkillRankUp,OnSkillRankDown,OnSkillRankUpBatch,OnSkillSkillEquiped,OnProfessionChange,OnSkillUpdate,OnProfessionPromote,OnSkillExchange,OnEquipUpdate}.Sum(value=>value?.GetInvocationList().Length??0);
        public N.Profession Profession=>N.Profession.Zhanshi;
        public long GetItemAmount(int id)=>throw Unexpected();
        public bool CanGetItemFromMapLocation(object value)=>throw Unexpected();
        public bool HasItem(int id,long count)=>throw Unexpected();
        public P.IProfessionItemData GetItemById(int id)=>throw Unexpected();
        public bool ContainsItemAtIndex(P.IProfessionItemData item)=>throw Unexpected();
        public bool IsSkillAvailableForCurProfession(int id)=>throw Unexpected();
        public P.IProfessionItemData GetItem(ulong index)=>throw Unexpected();
        public Dictionary<N.ItemType,Dictionary<int,P.IProfessionItemData>> GetEquipSkills(int plan)=>throw Unexpected();
        public void GetSkillItems(int plan,List<P.IProfessionItemData> items)=>throw Unexpected();
    }
    sealed class Tips : P.IProfessionTipDotSystem
    {
        public bool IsShowTipDot=>true;
        public bool TempLimitShowTip=>false;
        public Action OnTipDotShowChanged {get;set;}
        public P.SafeAction OnTipDotSystemInited {get;set;}=new P.SafeAction();
        public P.SafeAction OnTipDotSystemPreClear {get;set;}=new P.SafeAction();
        public P.TipDotGraphType? GetGraphType(string name)=>null;
    }
    // Player/save/popup boundaries are scoped spies. All native art, metadata,
    // resource operations, pools and icon components are the production adapters.
    sealed class Services : N.INpcAdventureSelectionBindings,N.INpcSelectionSkillBindings,P.IProfessionSkillIconBindings
    {
        public N.NpcSelectionAssets Assets;
        public O.OfflineNpcSelectionData Data;
        public O.OfflineNpcSelectionResources Resources;
        public Zjcs.Presentation.Home.DailyDungeonUiBindingModule Ui;
        public readonly Player Actor=new Player();
        public readonly Tips Tip=new Tips();
        public O.OfflineNpcSelectionIconManager Icons;
        public int MaximumPlayers=>Assets.MaximumPlayers;
        public int DefaultSkillPlanOfInfoPanel=>Assets.DefaultSkillPlanOfInfoPanel;
        public bool CanPinNpc=>false;
        public N.IItemIconManager ItemIcons=>Icons;
        public int SlotsCount(N.ItemType kind)=>kind==N.ItemType.ActiveSkill ? Assets.ActiveSlots : kind==N.ItemType.PassiveSkill ? Assets.PassiveSlots : throw Unexpected();
        public N.NpcInfo NpcInfo(int id)=>Data.NpcInfo(id);
        public N.OwnedSelectionNpc OwnedNpc(int id)=>null;
        public string ProfessionIconGuid(int profession)=>Assets.ProfessionImages.Single(row=>row.Profession==profession).AssetGuid;
        public N.INpcSelectionSpriteLease LoadSprite(string path)=>Resources.Sprite(path);
        public N.INpcSelectionSpriteLease LoadSpriteByGuid(string guid)=>Resources.SpriteByGuid(guid);
        public void BindWidgets(GameObject root)
        {
            Ui.BindNativeServices(root);
            foreach(var dot in root.GetComponentsInChildren<N.SkillPanelMismatchRedDotItem>(true))dot.SkillBindings=this;
        }
        public void SystemMessage(string key)=>throw Unexpected();
        public void CommitAssistSelection(IReadOnlyList<int> ids,Action success)=>throw Unexpected();
        public void Close(GameObject root)=>throw Unexpected();
        public N.INpcSelectionSkillPlayer Player=>Actor;
        public bool ManagerAvailable=>false;
        public P.SafeAction OnPlayerUpdate {get;}=new P.SafeAction();
        public P.IProfessionTipDotSystem TipDots=>Tip;
        public int SkillPlanMaxCount=>Assets.SkillPlanMaxCount;
        public bool IsSkillAvailableForProfession(int id,N.Profession profession)=>throw Unexpected();
        public P.IProfessionSkillIconPlayer MainPlayer=>Actor;
        public P.IProfessionSkillParameter GetItemParamSkill(P.IProfessionItemData item)=>item as P.IProfessionSkillParameter;
        public P.ProfessionSkillRankDefinition GetRank(int rank)=>Data.SkillRank(rank);
        public int GetMaxRankByQuality(P.Quality quality)=>Data.MaxRankAddition(quality);
        public int GetDebugProfessionRank(int id)=>throw Unexpected();
        public bool DebugShowSkillRank=>false;
        public event Action DebugShowSkillRankChanged;
        public int DebugSubscribers=>DebugShowSkillRankChanged?.GetInvocationList().Length??0;
        public bool IsSkillAvailableForProfession(int id,int profession)=>throw Unexpected();
        public bool IsPetSkill(P.IProfessionItemInfo item)=>throw Unexpected();
        public bool IsPlayerTarget(int type)=>throw Unexpected();
        public bool HasSkillSkin(int id){Require(id==0,"NPC snapshot retains its default skill skin");return false;}
        public P.IProfessionItemInfo GetItemInfo(int id)=>Data.ItemInfo(id);
        public void PopupSkillDetail(P.IProfessionItemData item,object provider)=>throw Unexpected();
        public void PopupSkillDetail(int id,long count)=>throw Unexpected();
        public P.ItemIconSkill GetIcon(int id,Transform parent)=>throw Unexpected();
        public P.ItemIconSkill GetIcon(P.IProfessionItemData item,Transform parent)=>throw Unexpected();
        public void RecycleIcon(P.ItemIconSkill icon)=>Icons.RecycleIcon(icon);
    }
    static InvalidOperationException Unexpected()=>new InvalidOperationException("The native selector must not read unrelated player rules through this item fixture.");
    static void Capture(string name)
    {
        var pixels=ScreenCapture.CaptureScreenshotAsTexture();
        File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),name),pixels.EncodeToPNG());
        Object.Destroy(pixels);
    }
    IEnumerator Start()
    {
        var steps=Check();
        while(true)
        {
            bool next;
            try{next=steps.MoveNext();}
            catch(Exception error){Debug.LogException(error);Completed?.Invoke(error.ToString());yield break;}
            if(!next)break;
            yield return steps.Current;
        }
        Completed?.Invoke(errors==0 ? null : "Unity errors: "+errors);
    }
    IEnumerator Check()
    {
        var assets=N.NpcSelectionAssets.LoadDefault();
        Require(assets.Items.All(row=>string.IsNullOrEmpty(row.IconEffect)),"selected skills have no unresolved asynchronous icon effect");
        var data=new O.OfflineNpcSelectionData(assets);
        var resources=new O.OfflineNpcSelectionResources(assets);
        var font=UnityEngine.Resources.Load<TMPro.TMP_FontAsset>("Combat/FZY4K-Dynamic");
        var ui=new Zjcs.Presentation.Home.DailyDungeonUiBindingModule(font);
        var services=new Services {Assets=assets,Data=data,Resources=resources,Ui=ui};
        var camera=new GameObject("Native NPC item camera").AddComponent<Camera>();camera.orthographic=true;camera.transform.position=new Vector3(0,0,-10);
        var canvas=new GameObject("Native NPC item canvas",typeof(RectTransform),typeof(Canvas),typeof(CanvasScaler),typeof(GraphicRaycaster)).GetComponent<Canvas>();
        canvas.renderMode=RenderMode.ScreenSpaceOverlay;
        var scale=canvas.GetComponent<CanvasScaler>();scale.uiScaleMode=CanvasScaler.ScaleMode.ScaleWithScreenSize;scale.referenceResolution=new Vector2(1080,2340);
        var staging=new GameObject("Inactive native injection",typeof(RectTransform));staging.SetActive(false);staging.transform.SetParent(canvas.transform,false);
        GameObject Instantiate(GameObject prefab,Transform parent)
        {
            var root=Object.Instantiate(prefab,staging.transform,false);root.SetActive(false);root.transform.SetParent(parent,false);services.BindWidgets(root);return root;
        }
        var previousImages=P.ProfessionImageResourceBridge.Provider;
        var previousPools=P.ProfessionGameObjectPoolBridge.Provider;
        P.ProfessionImageResourceBridge.Provider=image=>resources;
        P.ProfessionGameObjectPoolBridge.Provider=(scope,prefab,parent,world)=>Instantiate(prefab,parent);
        using(var attachments=new P.ItemIconAttachmentManager(resources,()=>assets.AttachmentConfig,new P.GAction()))
        {
            int popups=0;P.IProfessionItemData popupData=null;
            var context=new O.OfflineNpcSelectionItemContext(assets,data,services.Actor,new O.OfflineNpcSelectionColors(assets.Colors),
                value=>value.ToString(),key=>key,Instantiate,(item,owner,required,callback)=>{Require(required==0,"native grid popup count");popups++;popupData=item;});
            using(var icons=new O.OfflineNpcSelectionIconManager(assets,staging.transform,context,services,attachments,services.BindWidgets,Instantiate))
            {
                services.Icons=icons;
                var prefab=UnityEngine.Resources.Load<GameObject>("Dungeons/UI/NpcAdventureSelectNpcItem");Require(prefab,"complete current native NPC item");
                var root=Instantiate(prefab,staging.transform);var view=root.GetComponent<N.NpcAdventureSelectNpcItem>();view.Bind(services);
                int selected=0;var brief=data.CreateBrief(assets.Npcs.First().Id,30,1);
                view.Init(0,true,brief,id=>{Require(id==brief.NpcClassId,"native selection identity");selected++;return(true,selected%2==1 ? -1 : 0);});
                root.transform.SetParent(canvas.transform,false);root.SetActive(true);
                yield return new WaitForSeconds(1);
                Require(icons.BorrowedCount==8,"all eight native skill slots borrow production icons");
                Require(Field<Image>(view,"mNpcImage").sprite==assets.Images.Single(row=>row.Path=="Assets/Image/"+data.NpcInfo(brief.NpcClassId).FigureImage).Sprite,"actual current NPC figure");
                Require(!Field<W.WorldMultiLanguageText>(view,"mNpcNameText").Text.StartsWith("ui_"),"current official NPC name localized");
                var equipped=root.GetComponentsInChildren<P.ItemIconSkill>(true).Where(icon=>icon.myItemData!=null).ToArray();
                Require(equipped.Length>0 && equipped.All(icon=>icon.IconSprite && icon.QualityImg.sprite==assets.ItemConfig.GetQualityBgImage(icon.myItemData.GetQuality())),"actual skill sprites and rank quality backgrounds");
                foreach(var icon in equipped)
                {
                    icon.Button.onClick.Invoke();Require(ReferenceEquals(popupData,icon.myItemData),"native skill button preserves snapshot data");
                }
                Require(popups==equipped.Length,"native skill buttons dispatch exactly once");
                Field<Button>(view,"mSelectBtn").onClick.Invoke();Require(selected==1 && !Field<bool>(view,"mIsSelected"),"native item deselection");
                Field<Button>(view,"mSelectBtn").onClick.Invoke();Require(selected==2 && Field<bool>(view,"mIsSelected"),"native item reselection");
                yield return new WaitForEndOfFrame();
                Capture("current-npc-selection-item.png");
                // Exercise the native grid's null-item boundary separately from
                // configured NPC loadouts; this creates no new gameplay rule.
                int emptyClicks=0;
                var grid=root.GetComponent<N.SkillGrid>();grid.SetupEmptyIconClickHandler(kind=>emptyClicks++);
                grid.RefreshSlot(N.ItemType.ActiveSkill,0,null);
                var empty=root.GetComponentsInChildren<N.ItemIconEmpty>(true).Single();
                int before=popups;empty.Button.onClick.Invoke();
                Require(emptyClicks==1 && popups==before,"actual native empty icon dispatches only the grid empty-slot callback");
                yield return new WaitForEndOfFrame();Capture("current-npc-selection-item-empty.png");
                var nativeCases=assets.Levels.Select(row=>data.CreateBrief(row.ClassId,row.MinLevel,row.Rank)).ToArray();
                IEnumerable<O.OfflineNpcSelectionData.Skill> Skills(O.OfflineNpcSelectionData.Brief value)
                    =>Enumerable.Range(0,assets.ActiveSlots).Select(slot=>value.GetActiveSkillItem(slot,assets.DefaultSkillPlanOfInfoPanel))
                        .Concat(Enumerable.Range(0,assets.PassiveSlots).Select(slot=>value.GetPassiveSkillItem(slot,assets.DefaultSkillPlanOfInfoPanel)))
                        .OfType<O.OfflineNpcSelectionData.Skill>();
                foreach(bool number in new[]{false,true})
                {
                    brief=nativeCases.First(value=>Skills(value).Any(skill=>number ? data.SkillRank(skill.Rank).RankAddition>4 : data.SkillRank(skill.Rank).RankAddition>0 && data.SkillRank(skill.Rank).RankAddition<=4));
                    view.Init(0,true,brief,id=>(true,0));
                    yield return null;
                    var stars=root.GetComponentsInChildren<P.ItemIconSkill>(true)
                        .Where(icon=>icon.myItemData is O.OfflineNpcSelectionData.Skill skill && (number ? data.SkillRank(skill.Rank).RankAddition>4 : data.SkillRank(skill.Rank).RankAddition>0 && data.SkillRank(skill.Rank).RankAddition<=4)).ToArray();
                    Require(stars.Length>0,"configured native NPC star sample");
                    foreach(var icon in stars)
                    {
                        var skill=(O.OfflineNpcSelectionData.Skill)icon.myItemData;int addition=data.SkillRank(skill.Rank).RankAddition;
                        if(number)Require(icon.SkillStarInfo.StarNum.gameObject.activeInHierarchy && icon.SkillStarInfo.StarNum.Text==addition.ToString(),"native high-star number and quality sprite");
                        else Require(icon.SkillStarInfo.StarMiniInfo.gameObject.activeInHierarchy && !icon.SkillStarInfo.StarNum.gameObject.activeInHierarchy,"native low-star mini layout");
                    }
                    yield return new WaitForEndOfFrame();Capture(number ? "current-npc-selection-item-star-number.png" : "current-npc-selection-item-star-mini.png");
                }
                root.SetActive(false);yield return null;
                Require(icons.BorrowedCount==0 && resources.OutstandingOperations==1 && services.Actor.Subscribers==0 && services.DebugSubscribers==0,
                    "disable releases icon/sprite/listener leases; the original attachment manager retains only its cached hint prefab (icons="+icons.BorrowedCount+", resources="+resources.OutstandingOperations+", player="+services.Actor.Subscribers+", debug="+services.DebugSubscribers+")");
                root.SetActive(true);yield return null;Require(icons.BorrowedCount==8,"native item reopens using the pools");
                root.SetActive(false);Object.Destroy(root);yield return null;
            }
        }
        Require(resources.OutstandingOperations==0,"disposing the original attachment manager releases its cached prefab");
        P.ProfessionImageResourceBridge.Provider=previousImages;P.ProfessionGameObjectPoolBridge.Provider=previousPools;
        ui.Dispose();Object.Destroy(staging);Object.Destroy(canvas.gameObject);Object.Destroy(camera.gameObject);yield return null;
        Require(errors==0,"complete native item flow has no Unity errors");
        Debug.Log("CURRENT_NPC_SELECTION_ITEM_FLOW_PASSED current native item, original controllers, production resource/data/icon services, skill sprites and rank quality, original popup arguments, selection and release. Player/save/popup host boundaries use scoped spies; the production window is not certified by this fixture.");
    }
}
