using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Offline.TreasureUI;
using Zjcs.Official.ItemFilterListUI;
using Zjcs.Official.HomeExperienceRules;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TreasurePanelUI;
using Zjcs.Official.TreasurePromoteUI;
using Zjcs.Official.TreasureUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Object=UnityEngine.Object;

public static partial class TreasurePanelRowsNativeValidation
{
    private sealed class Context:IProfessionItemIconContext,IProfessionItemColors
    {
        public ItemIconConfig Config{get;set;}public Object GrayConfig=>null;
        public IProfessionItemColors Colors=>this;public IProfessionItemPlayer Player{get;set;}
        public OfflineTreasureDetailConfiguration Data;
        public Action<int,Action<GameObject>> Popup;
        public Color Green=>Color.green;public Color White=>Color.white;public Color LightRed=>Color.red;
        public Color GetTextColor(ThemeColorType theme,ColorType type)=>Color.white;
        public IProfessionItemInfo GetItemInfo(int id)=>Data.GetItem(id);
        public object Compact(long count)=>count.ToString();public object CultureText(string key)=>Data.TextValue(key);
        public string GetItemNameKey(int id)=>"item_"+id+"_name";
        public bool TryGetSourceData(int id,out IReadOnlyList<IProfessionItemSource> rows){rows=null;return false;}
        public bool CanMerge(int id,bool recursion)=>false;public object GetLocationInfos(int id)=>null;
        public void SetUIGray(Object config,GameObject target,bool gray){if(gray)throw new InvalidOperationException("Unexpected gray missing-item display.");}
        public void SetSoundSwitch(ProfessionItemSoundSwitch value,GameObject emitter){}
        public GameObject Instantiate(GameObject prefab,Transform parent,EUIInstantiateFlag flag=EUIInstantiateFlag.All)=>Object.Instantiate(prefab,parent,false);
        public void InstantiateAsync(string prefab,Transform parent,Action<GameObject> callback)=>throw new NotSupportedException();
        public void PopupInfoDialog(IProfessionItemData data,IWindowOperator owner,long required,Action<GameObject> callback)=>Popup(data.Id,callback);
        public void PopupInfoDialog(IProfessionItemInfo data,IWindowOperator owner,long required,Action<GameObject> callback)=>Popup(data.ClassId,callback);
    }
    private static T Field<T>(object owner,string name)
    {
        for(var type=owner.GetType();type!=null;type=type.BaseType){var field=type.GetField(name,BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.Instance);if(field!=null)return (T)field.GetValue(owner);}
        throw new MissingFieldException(name);
    }
    public static void Import()
    {
        Require(Path.GetFullPath(Application.dataPath)==Path.Combine(Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_TREASURE_PROMOTE_PROJECT")),"Assets"),"Explicit independent source project.");
        var prefab=Resources.Load<GameObject>("Treasure/NativePanelRows/TreasurePanelTreasureSet");
        Require(prefab&&prefab.GetComponentsInChildren<Component>(true).All(component=>component),"Complete original set imports without missing scripts.");
        Require(prefab.GetComponent<TreasureSet>()&&prefab.GetComponentsInChildren<TreasureMultiLayerItem>(true).Length>0,"Original set and double-icon cells are present.");
        Debug.Log("TREASURE_PANEL_SET_IMPORT_PASSED");
    }
    private static void Click(Button button)
    {
        Canvas.ForceUpdateCanvases();var rect=(RectTransform)button.transform;
        var data=new PointerEventData(EventSystem.current){button=PointerEventData.InputButton.Left};
        var hits=new List<RaycastResult>();bool found=false;
        // Full-panel close masks contain interactive children. Choose an exposed point on the authored target.
        foreach(var uv in new[]{new Vector2(.5f,.5f),new Vector2(.05f,.05f),new Vector2(.95f,.05f),new Vector2(.05f,.95f),new Vector2(.95f,.95f)}){
            data.position=RectTransformUtility.WorldToScreenPoint(camera,rect.TransformPoint(new Vector2(Mathf.Lerp(rect.rect.xMin,rect.rect.xMax,uv.x),Mathf.Lerp(rect.rect.yMin,rect.rect.yMax,uv.y))));
            if(data.position.x<0||data.position.y<0||data.position.x>=target.width||data.position.y>=target.height)continue;
            hits.Clear();EventSystem.current.RaycastAll(data,hits);
            if(hits.Count>0&&ExecuteEvents.GetEventHandler<IPointerClickHandler>(hits[0].gameObject)==button.gameObject){found=true;break;}
        }
        Require(found,"Original native button has an exposed process-local raycast target: "+button.name);
        ExecuteEvents.ExecuteHierarchy(hits[0].gameObject,data,ExecuteEvents.pointerDownHandler);
        ExecuteEvents.ExecuteHierarchy(hits[0].gameObject,data,ExecuteEvents.pointerUpHandler);
        ExecuteEvents.ExecuteHierarchy(hits[0].gameObject,data,ExecuteEvents.pointerClickHandler);
    }
    private static IEnumerator Steps()
    {
        camera=new GameObject("Owned native set render camera").AddComponent<Camera>();camera.transform.position=new Vector3(0,0,-10);
        camera.orthographic=true;camera.orthographicSize=731.5f;camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.08f,.08f,.08f,1);
        target=new RenderTexture(675,1463,24);target.Create();camera.targetTexture=target;
        var canvas=new GameObject("Native set component host",typeof(RectTransform),typeof(Canvas),typeof(CanvasScaler),typeof(GraphicRaycaster)).GetComponent<Canvas>();
        canvas.renderMode=RenderMode.ScreenSpaceCamera;canvas.worldCamera=camera;canvas.planeDistance=1;
        var scaler=canvas.GetComponent<CanvasScaler>();scaler.uiScaleMode=CanvasScaler.ScaleMode.ScaleWithScreenSize;scaler.referenceResolution=new Vector2(1080,2340);
        new GameObject("Process-only pointer events").AddComponent<EventSystem>();
        var stage=new GameObject("Inactive injection slot",typeof(RectTransform));stage.transform.SetParent(canvas.transform,false);stage.SetActive(false);
        // The source row's root is authored relative to its enclosing panel's left edge.
        var stageRect=(RectTransform)stage.transform;stageRect.anchorMin=stageRect.anchorMax=new Vector2(0,.5f);stageRect.anchoredPosition=Vector2.zero;
        var hud=OfflineHomeHudAssets.LoadDefault();fonts=hud.CreateFontService();fonts.Initialize();
        var detail=OfflineTreasureDetailAssets.LoadDefault();var config=new OfflineTreasureDetailConfiguration(detail.Configuration);
        var rows=Resources.Load<OfflineTreasureSlotsAssets>("Treasure/NativePanelRows/OfflineTreasurePanelAssets");
        var gift=OfficialPartnerGiftPageAssetCatalog.LoadDefault();
        var texts=config.Texts.ToDictionary(row=>row.Key,row=>row.Value).Concat(rows.Texts.ToDictionary(row=>row.Key,row=>row.Value)).GroupBy(row=>row.Key).ToDictionary(group=>group.Key,group=>group.Last().Value);
        var locale=new OfflinePartnerLocalizationService(new TextAsset(new JObject{["texts"]=new JArray(texts.Select(row=>new JObject{["key"]=row.Key,["text"]=row.Value}))}.ToString()));
        LanguageManager.Initialize(locale);
        var imageCatalog=ScriptableObject.CreateInstance<OfflineProfessionImageCatalog>();
        imageCatalog.Entries=detail.Images.Entries.Concat(gift.Images.Entries).Concat(Resources.Load<OfflineProfessionImageCatalog>("Treasure/NativePanelRows/OriginalPanelAttachmentImages").Entries)
            .GroupBy(row=>row.Path).Select(group=>group.Last()).ToArray();
        var loader=new OfflineProfessionImageResourceLoader(imageCatalog);ProfessionImageResourceBridge.Provider=_=>loader;
        string saveRoot=Path.Combine(Work,"isolated-saves");var creation=CharacterCreationOfflineService.OpenDefault(saveRoot);
        string slot=creation.CreateSlot();var draft=creation.OpenDraft(slot);draft.name="古遗物列表";
        Require(creation.TryCreateCharacter(slot,draft,out string error)&&creation.TrySetInitialWeapon(slot,CharacterCreationOfflineService.SwordInitialWeaponType,out error),"Create actual isolated role: "+error);
        var profiles=new ProfileSlotCatalog(saveRoot);var profile=OfflineMainlineProgressSession.OpenCharacter(profiles,slot);
        var rules=OfflineTreasureCatalog.Load();var tipCatalog=OfflineTreasureTipCatalog.LoadDefault();
        var ids=tipCatalogIds(config,rules);
        int inactive=ids[0],merge=ids[1],missing=ids[2],piece=rules.GetTreasure(merge).TreasurePieceId;
        var costs=new OfflineTreasureCostRules(rules,id=>config.GetItem(id).Quality);
        Require(profile.ApplyInventoryTransaction("set-seed",next=>{
            next.Player.Inventory.RemoveAll(row=>config.GetItem(row.ItemId)?.ItemType==305||config.GetItem(row.ItemId)?.ItemType==306);
            next.Player.CharacterProperties.Treasures.Clear();
            next.Player.Inventory.Add(new OfflineItemStack{ItemId=inactive,Count=1});
            next.Player.CharacterProperties.Treasures.Add(new OfflineCharacterTreasure{ClassId=inactive,Active=false,Star=0});
            var budget=costs.GetMergeMaterials(merge);
            foreach(var fee in costs.GetUpgradeMaterials(inactive,0,1)){budget.TryGetValue(fee.Key,out long before);budget[fee.Key]=before+fee.Value;}
            foreach(var fee in budget.Where(row=>row.Key>0)){
                var stack=next.Player.Inventory.FirstOrDefault(row=>row.ItemId==fee.Key);
                if(stack==null)next.Player.Inventory.Add(new OfflineItemStack{ItemId=fee.Key,Count=fee.Value});else stack.Count+=fee.Value;
            }
        }).IsApplied,"Seed exact original fees, inactive body and mergeable fragment stack.");
        var growthTables=Zjcs.Offline.HomeExperienceUI.OfflineHomeExperienceConfiguration.LoadDefault().CreateTables();
        Func<OfflinePlayerProgress,TreasureSlotLevelEnvironment> environment=p=>{
            var sourceEnvironment=new Zjcs.Offline.HomeExperienceUI.OfflineHomeExperienceEnvironmentSource(()=>p,growthTables,()=>false,_=>0);
            var state=sourceEnvironment.Capture();var growth=Zjcs.Offline.HomeExperienceUI.OfflineHomeExperienceProjection.Capture(p,growthTables,state);
            return new TreasureSlotLevelEnvironment{BaseLevel=growth.BaseLevel,Level=growth.Level,PlayerBlessLevel=growth.GetCurBlessPlayerLevel(),
                WorldRank=(int)state.PlanesRank,ServerRecordSeason=state.ServerRecordSeason,ActiveRecordSeason=state.CurrentRecordData?.Season};
        };
        var slots=new OfflineTreasureSlotService(profile,OfflineTreasureSlotCatalog.LoadDefault(),OfflineTreasureSlotLevelCatalog.LoadDefault(),environment);
        var tips=new OfflineTreasureTipService(profile,rules,tipCatalog,slots);var dots=new TipDots();int failures=0,popups=0,pieceCallbacks=0,lastId=0;
        var icons=new OfflineTreasureIconServices(profile,tips,slots,id=>config.GetItem(id),dots,()=>1,(go,gray)=>{},result=>throw new Exception(result.Message),_=>false);
        var services=new OfflineTreasureSetServices(tips.Cultivation,icons,id=>config.GetItem(id).ItemType==306,result=>{failures++;},go=>pieceCallbacks++);
        var itemContext=new Context{Config=gift.IconConfig,Data=config,Player=icons};
        var pieces=new OfflineTreasurePieceServices(profile,tips.Cultivation,rules,config,icons);
        int added=0;
        pieces.OnTreasureAdd+=item=>{
            added++;
            var committed=OfflineMainlineProgressSession.OpenCharacter(profiles,slot);
            Require(committed.InventoryCount(item.Id)>0,"Shared fragment addition event observes a durable inventory grant.");
        };
        var commonBindings=new OfflinePartnerGiftRuntimeBindings(profile,OfficialPartnerAssetCatalog.LoadDefault(),gift,id=>config.GetItem(id),key=>texts.TryGetValue(key,out string value)?value:key,loader);
        itemContext.Popup=(id,callback)=>{popups++;lastId=id;Require(callback!=null,"Original detail request retains operation callback.");};
        var attachments=new ItemIconAttachmentManager(loader,()=>Resources.Load<ItemIconAttachmentConfig>("Treasure/NativePanelRows/OriginalPanelAttachmentConfig"),new GAction());
        var borrowStage=new GameObject("Inactive attachment injection slot");borrowStage.transform.SetParent(canvas.transform,false);borrowStage.SetActive(false);
        var uiScope=OfflineUiBindingModule.Register(canvas.transform,new OfflineUiBindings{
            Localize=key=>texts.TryGetValue(key,out string value)?value:key,Font=()=>hud.defaultFont,Images=_=>loader,
            Pool=(scope,prefab,parent,keepWorld)=>{
                var borrowed=Object.Instantiate(prefab,borrowStage.transform,false);
                OfflineTreasureIconBinding.Bind(borrowed,itemContext,icons,attachments,key=>texts.TryGetValue(key,out string value)?value:key,()=>hud.defaultFont);
                borrowed.transform.SetParent(parent,keepWorld);return borrowed;
            }
        });
        var go=Object.Instantiate(Resources.Load<GameObject>("Treasure/NativePanelRows/TreasurePanelTreasureSet"),stage.transform,false);
        OfflineTreasureIconBinding.Bind(go,itemContext,icons,attachments,key=>texts.TryGetValue(key,out string value)?value:key,()=>hud.defaultFont);
        foreach(var icon in go.GetComponentsInChildren<ItemIconTreasurePiece>(true))icon.Configure(pieces);
        foreach(var dot in go.GetComponentsInChildren<TreasureCanMergeRedDotItem>(true)){dot.Configure(pieces);((ProfessionPlayerUIBase)dot).Configure(commonBindings);}
        foreach(var actor in go.GetComponentsInChildren<MonoBehaviour>(true).OfType<ITreasureSetActor>())actor.ConfigureSet(services);
        var audio=ScriptableObject.CreateInstance<OfflineProfessionAudioCatalog>();var native=JObject.Parse(File.ReadAllText(Path.Combine(Work,"set-native.json")));
        audio.Events=((JObject)native["audio"]).Properties().Select(row=>new OfflineProfessionAudioCatalog.Entry{EventId=(uint)row.Value["event"]["id"],Clip=AssetDatabase.LoadAssetAtPath<AudioClip>(AssetDatabase.GUIDToAssetPath((string)row.Value["pointer"]["guid"]))}).ToArray();
        var sound=new GameObject("Owned muted native click audio").AddComponent<OfflineProfessionSoundHost>();sound.Bind(audio);
        foreach(var click in go.GetComponentsInChildren<UIClickSound>(true))click.AkEvent.InstanceHost=sound;
        var set=go.GetComponent<TreasureSet>();var cells=set.ItemSlot.GetComponentsInChildren<TreasureMultiLayerItem>(true);
        Require(cells.Length>=3,"Actual original set contains authored cell slots.");
        stage.SetActive(true);go.SetActive(true);
        for(int i=0;i<cells.Length;i++)cells[i].gameObject.SetActive(i<3);
        var source=new[]{inactive,piece,missing};
        for(int i=0;i<3;i++)set.OnRefreshItem(cells[i].transform,new ShowMultiLayerItemInfo{ItemInfo=config.GetItem(source[i]),ItemData=icons.GetItemById(source[i])});
        yield return null;yield return null;Canvas.ForceUpdateCanvases();Capture("01-native-set-inactive-piece-missing");
        Require(cells[0].ItemIcon.myItemData!=null&&cells[1].ItemIconPiece.myItemData!=null&&cells[2].ItemIcon.myItemData==null,"Original body, fragment and unowned branches bind actual inventory.");
        Require(!cells[0].ItemIconPiece.gameObject.activeSelf&&!cells[1].ItemIcon.gameObject.activeSelf,"Original double-icon switches hide the alternate icon.");
        Require(cells[0].ItemIcon.IconAnim.clip==cells[0].ItemIcon.UnactivateAnim,"Inactive owned item uses original animated hint state.");
        Require(pieces.GetUpgradePieceCount(piece)==costs.GetUpgradeMaterials(merge,-1,0)[piece],"Shared fragment query preserves the absent-body merge requirement.");
        string save=Path.Combine(profiles.GetSlotDirectory(slot),"city-save.json");var before=File.ReadAllBytes(save);
        Directory.CreateDirectory(save+".tmp");
        try{Click(cells[0].ItemIcon.Button);Require(failures==1&&!icons.GetState(icons.GetItemById(inactive)).Active&&before.SequenceEqual(File.ReadAllBytes(save)),"Native activation save failure rolls back state and file.");}
        finally{Directory.Delete(save+".tmp");}
        Click(cells[0].ItemIcon.Button);yield return null;
        Require(icons.GetState(icons.GetItemById(inactive)).Active&&popups==0,"Original icon retry activates durably without opening detail.");
        Require(added==0,"Activating an owned body does not publish a spurious addition.");
        var fees=costs.GetMergeMaterials(merge);var beforeFees=fees.ToDictionary(row=>row.Key,row=>profile.InventoryCount(row.Key));
        Click(cells[1].ItemIconPiece.Button);yield return null;yield return null;Capture("02-native-set-after-merge");
        Require(icons.GetState(icons.GetItemById(merge)).Active&&cells[1].ItemIcon.gameObject.activeSelf&&!cells[1].ItemIconPiece.gameObject.activeSelf,"Committed merge refresh switches the same native cell to its active body.");
        Require(cells[1].ItemIcon.myInfo.ClassId==merge&&Field<List<ItemIconTreasurePiece>>(set,"mIconTreasurePieces").Count==0,"Original refresh removes its cached fragment reference.");
        Require(added==1,"Shared fragment owner publishes the newly granted body exactly once.");
        Require(pieces.GetUpgradePieceCount(piece)==costs.GetUpgradeMaterials(merge,0,1)[piece],"Shared query follows the committed body's next promotion requirement.");
        foreach(var fee in fees)Require(profile.InventoryCount(fee.Key)==beforeFees[fee.Key]-fee.Value,"Native merge debits exact original fee: "+fee.Key);
        Click(cells[0].ItemIcon.Button);Require(popups==1&&lastId==inactive,"Active body routes the original operation-enabled detail request.");
        Click(cells[2].ItemIcon.Button);Require(popups==2&&lastId==missing,"Unowned body opens info without creating inventory.");
        var refresh=typeof(OfflineTreasureIconServices).GetField("OnTreasureRefresh",BindingFlags.Instance|BindingFlags.NonPublic);
        go.SetActive(false);Require(refresh.GetValue(icons)==null&&Field<List<ItemIconTreasurePiece>>(set,"mIconTreasurePieces").Count==0,"Disable clears native cache and all child refresh listeners.");
        go.SetActive(true);set.OnRefreshItem(cells[1].transform,new ShowMultiLayerItemInfo{ItemInfo=config.GetItem(piece)});
        yield return null;yield return null;
        Action<GameObject> pieceCallback=null;itemContext.Popup=(id,callback)=>{popups++;lastId=id;pieceCallback=callback;};
        Click(cells[1].ItemIconPiece.Button);Require(lastId==piece&&pieceCallback!=null,"Insufficient fragment routes its original detail callback.");
        pieceCallback(go);Require(pieceCallbacks==1,"Fragment detail callback requests the original ShowBtns operation from its owner.");
        Object.Destroy(go);yield return null;Require(refresh.GetValue(icons)==null,"Destroy/reopen lifecycle releases the set and icon subscriptions.");
        var cold=OfflineMainlineProgressSession.OpenCharacter(profiles,slot);
        Require(cold.Save.Player.CharacterProperties.Treasures.Count(row=>(row.ClassId==inactive||row.ClassId==merge)&&row.Active)==2,"Native activation and merge survive cold save reopen.");
        Require(failures==1&&dots.OnTipDotShowChanged==null,"Only injected failure occurs and tip subscriptions are released.");
        commonBindings.Dispose();pieces.Dispose();attachments.Dispose();icons.Dispose();uiScope.Dispose();ProfessionImageResourceBridge.Provider=null;
    }
    private static int[] tipCatalogIds(OfflineTreasureDetailConfiguration config,OfflineTreasureCatalog rules)
    {
        var payload=JObject.Parse(Resources.Load<TextAsset>("Treasure/treasure-panel-catalog").text);
        return payload["Items"].Where(row=>(int)row["ItemType"]==305).Select(row=>(int)row["ClassId"])
            .Where(id=>rules.GetTreasure(id)?.TreasurePieceId>0&&config.GetItem(id).IconEffect=="").Take(3).ToArray();
    }
}
