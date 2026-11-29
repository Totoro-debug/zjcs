using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using Newtonsoft.Json.Linq;
using TMPro;
using UnityEditor;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.EventSystems;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Offline.TreasureUI;
using Zjcs.Official.ItemFilterListUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TreasurePanelUI;
using Zjcs.Official.TreasurePromoteUI;
using Zjcs.Official.TreasureUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using P=Zjcs.Official.PartnersUI;
using Object=UnityEngine.Object;

public static partial class TreasurePanelRowsNativeValidation
{
    private static void CheckOriginalElementTabImport()
    {
        var prefab=Resources.Load<GameObject>("Treasure/NativeElement/TreasureElementPage");
        Require(prefab&&prefab.GetComponentsInChildren<Component>(true).All(value=>value),"Complete original element page imports without missing scripts.");
        Require(prefab.GetComponent<TreasureElementTab>()&&prefab.GetComponentsInChildren<MultiLayerItemPanel>(true).Length==1,"Original page and layered-list components exist.");
        var page=prefab.GetComponent<TreasureElementTab>();
        Require(page.MultiLayerItemPanel.LoopScroll.DefaultPrefabSource.Prefabs.All(value=>value),"Every original recycled row prefab resolves.");
        Require(page.MultiLayerItemPanel.DefaultItemSet&&page.MultiLayerItemPanel.LoopScroll.DefaultPrefabSource.Prefabs.Contains(page.MultiLayerItemPanel.DefaultItemSet.gameObject),"External prefab component and root retain their distinct file IDs and the same prefab identity.");
    }

    private static string Label(WorldMultiLanguageText text)=>text.Text;
    private static object Invoke(object owner,string name,params object[] args)=>owner.GetType().GetMethod(name,BindingFlags.NonPublic|BindingFlags.Instance).Invoke(owner,args);
    private static void ClickTab(WorldTabItem tab)
    {
        Canvas.ForceUpdateCanvases();var rect=(RectTransform)tab.transform;
        var data=new PointerEventData(EventSystem.current){position=RectTransformUtility.WorldToScreenPoint(camera,rect.TransformPoint(rect.rect.center)),button=PointerEventData.InputButton.Left};
        var hits=new List<RaycastResult>();EventSystem.current.RaycastAll(data,hits);
        Require(hits.Count>0&&ExecuteEvents.GetEventHandler<IPointerClickHandler>(hits[0].gameObject)==tab.gameObject,"Original sort tab wins process-local raycast.");
        ExecuteEvents.ExecuteHierarchy(hits[0].gameObject,data,ExecuteEvents.pointerClickHandler);
    }
    private sealed class TabModeration:IWorldContentModerationServices
    {
        public event Action<HashSet<long>> DisabledUpdated {add{}remove{}}
        public bool CheckDisabled(int type)=>false;
        public void ShowError(int code)=>throw new Exception("Unexpected content-moderation click.");
    }

    private static IEnumerator CheckElementTab(OfflineMainlineProgressSession profile,OfflineTreasureCatalog rules,
        OfflineTreasureTipService tips,OfflineTreasureSlotService slots,OfflineTreasureIconServices icons,
        OfflineTreasureDetailConfiguration config,Canvas canvas,IItemIconAttachmentManager attachments,
        OfflineTreasurePieceServices pieces,OfflinePartnerGiftRuntimeBindings common,OfflineHomeHudAssets hud,
        OfflineProfessionSoundHost sound,ITreasureSetServices sets,IProfessionItemIconContext context,string savePath,ProfileSlotCatalog profiles,string slot)
    {
        var assets=Resources.Load<OfflineTreasureSlotsAssets>("Treasure/NativeElement/OfflineTreasureElementAssets");
        var languageRows=config.Texts.ToDictionary(row=>row.Key,row=>row.Value);
        foreach(var row in assets.Texts)languageRows[row.Key]=row.Value;
        var planData=OfflineBattlePlanUiCatalog.LoadDefault();
        foreach(var row in planData.Texts)languageRows[row.Key]=row.Value;
        string Localize(string key)=>languageRows.TryGetValue(key,out string value)?value:key;
        var locale=new OfflinePartnerLocalizationService(new TextAsset(new JObject{["texts"]=new JArray(languageRows.Select(row=>new JObject{["key"]=row.Key,["text"]=row.Value}))}.ToString()));
        LanguageManager.Initialize(locale);ItemFilterListText.Formatter=(key,args)=>locale.GetTextFormated(key,locale.CurrentLanguage,args);
        var detail=OfflineTreasureDetailAssets.LoadDefault();
        var images=new OfflineProfessionImageResourceLoader(detail.Images);
        var properties=new OfflineProfessionPropertyBindings(detail.PropertyConfiguration,images,locale,
            (owner,path,name,desc,x)=>throw new Exception("Unexpected property popup."),(owner,rank,desc,effect,disabled,season)=>{});
        var previousProps=ProfessionPropertyBindings.Current;ProfessionPropertyBindings.Current=properties;
        var definitions=JObject.Parse(Resources.Load<TextAsset>("Treasure/treasure-panel-catalog").text)["Items"];
        var selected=definitions.Where(row=>(int)row["ItemType"]==305&&(int)row["ElementType"]==(int)Zjcs.Official.TreasureSlots.ElementType.Wind).Select(row=>(int)row["ClassId"]).Take(80).ToArray();
        Require(selected.Length==80,"Use enough actual wind relics to exercise recycling and offscreen jump candidates.");
        Require(profile.ApplyInventoryTransaction("element-tab-seed",next=>{
            next.Player.Inventory.RemoveAll(row=>config.GetItem(row.ItemId)?.ItemType==305||config.GetItem(row.ItemId)?.ItemType==306);
            next.Player.CharacterProperties.Treasures.Clear();next.Player.CharacterProperties.TreasureSlots.Elements.Clear();
            foreach(int id in selected){next.Player.Inventory.Add(new OfflineItemStack{ItemId=id,Count=1});next.Player.CharacterProperties.Treasures.Add(new OfflineCharacterTreasure{ClassId=id,Active=false,Star=0});}
        }).IsApplied,"Persist the native page's actual isolated inventory.");
        icons.Synchronize();
        var host=new GameObject("Original element page host",typeof(RectTransform));host.SetActive(false);host.transform.SetParent(canvas.transform,false);
        var hostRect=(RectTransform)host.transform;
        var authored=JObject.Parse(File.ReadAllText(Path.Combine(Work,"element-parent-layout.json")))["layout"];
        Vector2 Vec(string key)=>new Vector2((float)authored[key]["x"],(float)authored[key]["y"]);
        hostRect.anchorMin=Vec("m_AnchorMin");hostRect.anchorMax=Vec("m_AnchorMax");hostRect.pivot=Vec("m_Pivot");
        hostRect.sizeDelta=Vec("m_SizeDelta");hostRect.anchoredPosition=Vec("m_AnchoredPosition");
        OfflineTreasurePanelBinding binding=null;
        var panel=new OfflineTreasurePanelServices(profile,rules,icons,(prefab,parent)=>binding.Instantiate(prefab,parent));
        binding=new OfflineTreasurePanelBinding(canvas.transform,context,icons,attachments,pieces,sets,panel,common,Localize,()=>hud.defaultFont,sound);
        var root=binding.Instantiate(Resources.Load<GameObject>("Treasure/NativeElement/TreasureElementPage"),host.transform);
        var tab=root.GetComponent<TreasureElementTab>();
        var names=new OfflineTreasurePlanNameService(profile,OfflineTreasureSlotCatalog.LoadDefault().MaxPlanCount,planData.NameMaximum(0));
        var plans=new OfflineTreasurePlanWidgetServices(profile,slots,names,planData,0,()=>false,()=>false,
            (owner,key,accepted)=>throw new Exception("Unexpected plan confirmation."),(code,args)=>throw new Exception("Unexpected plan error."),message=>{},result=>throw new Exception(result.Message));
        var iconFactory=new OfflineTreasureIconFactory(context,icons,attachments,Localize,()=>hud.defaultFont,sound);
        var requests=new OfflineTreasurePlanRequests(slots,result=>throw new Exception(result.Message));
        var slotServices=new OfflineTreasureSlotsPanelServices(icons,plans,requests,slots,iconFactory,rules.Settings.TreasureSlotPropAddRate);
        OfflineTreasureSlotsPanel.BindTree(root,slotServices,assets,new TabModeration(),hud.defaultFont,Localize,(clip,emitter)=>{});
        var limited=new HashSet<TreasureElementFunction>();bool disabled=false;int errors=0,gacha=0,failed=0;
        var service=new OfflineTreasureElementTabServices(profile,tips,slots,icons,OfflineTreasurePropertyCatalog.LoadDefault(),panel,tab,properties,
            type=>type*100L,limited.Contains,()=>disabled,element=>Localize("ElementType."+(Zjcs.Official.TreasureSlots.ElementType)element),
            languageRows.ContainsKey,code=>errors=code,()=>gacha++,result=>failed++);
        foreach(var actor in root.GetComponentsInChildren<MonoBehaviour>(true).OfType<ITreasureElementTabActor>())actor.ConfigureElement(service);
        var slotContent=root.GetComponentInChildren<Zjcs.Official.TreasureSlotsUI.TreasureSlotsPanelContent>(true);
        Require(Zjcs.Official.HomeHudUI.HomeHudResourceScope.Resolve(slotContent.gameObject)==assets,"Injected resource services resolve before native controls are enabled, as in the original container.");
        void Show(TreasureTabCatalog catalog){slotContent.Init(TreasureElementTabRules.ToElementType(catalog));tab.Show(catalog);}
        host.SetActive(true);Show(TreasureTabCatalog.Wind);
        yield return null;yield return null;Canvas.ForceUpdateCanvases();Capture("05-complete-native-element-page");
        Require(tab.MultiLayerItemPanel.DataSourceList.Count==80&&tab.MultiLayerItemPanel.LoopScroll.totalCount>5,"Original page projects the actual role into grouped scroll rows.");
        Require(Label(Field<WorldMultiLanguageText>(tab,"mOwnCountText"))=="80","Original owned header counts active and inactive bodies.");
        Require(Field<Image>(tab,"mElementAddIcon").sprite&&Field<Image>(tab,"mElementAddIcon").sprite==Field<Image>(tab,"mElementReduceIcon").sprite,"Original small-icon path resolves and is shared by both elemental labels.");
        Require(Label(Field<WorldMultiLanguageText>(tab,"mElementAddValue"))==Zjcs.Official.TreasureDetailUI.TreasureViewLanguage.FormatPropString((int)ProfessionPropertyType.WindDamageAdd,(long)ProfessionPropertyType.WindDamageAdd*100L,false,false),"Header uses the original WindDamageAdd raw property and formatting.");
        Require(Field<Button>(tab,"mFastActiveBtn").gameObject.activeInHierarchy,"Source qualification exposes one-click activation.");
        var jump=Field<Button>(tab,"mJumpToTargetItemBtn");
        Require(jump.gameObject.activeInHierarchy&&(int)Invoke(tab,"FindShowTipItemId")>=0,"Original viewport search finds an offscreen actionable row.");
        var scroll=tab.MultiLayerItemPanel.LoopScroll;var before=scroll.content.anchoredPosition;
        Click(jump);yield return new WaitForSeconds(.1f);tab.Hide();
        Require(Field<System.Threading.CancellationTokenSource>(tab,"mJumpCts")==null,"Closing during the original jump cancels and disposes its pending delay.");
        yield return new WaitForSeconds(1.1f);Show(TreasureTabCatalog.Wind);yield return null;yield return null;
        before=scroll.content.anchoredPosition;Click(jump);yield return new WaitForSeconds(1.15f);
        Require(scroll.content.anchoredPosition!=before,"Process-local jump button animates the actual original scroll.");Capture("06-native-element-jump");
        tab.Hide();Require(Field<System.Threading.CancellationTokenSource>(tab,"mJumpCts")==null,"Closing cancels and disposes the original delayed jump source.");
        Show(TreasureTabCatalog.Wind);yield return null;yield return null;
        var filter=tab.MultiLayerItemPanel.FilterSortPanel;Click(filter.SwitchBtn);yield return new WaitForSeconds(.35f);
        Require(filter.FilterSortDialog.activeSelf,"Original filter button opens its authored dialog.");
        var qualityOption=filter.GetComponentsInChildren<P.FilterGroupItemForRank>(true).First(option=>option.gameObject.activeInHierarchy&&selected.Any(id=>(int)config.GetItem(id).Quality==(int)option.FilterType)&&selected.Count(id=>(int)config.GetItem(id).Quality==(int)option.FilterType)<selected.Length);
        Click(qualityOption.GetComponent<P.SwitchShowBtn>().Buton);yield return null;yield return null;
        var displayed=Enumerable.Range(0,scroll.totalCount).Select(tab.MultiLayerItemPanel.GetItemLayerInfoByIndex).OfType<SetMultiLayerItemInfo>().SelectMany(row=>row.ItemIds).ToArray();
        Require(displayed.Length==selected.Count(id=>(int)config.GetItem(id).Quality==(int)qualityOption.FilterType)&&displayed.All(id=>(int)config.GetItem(id).Quality==(int)qualityOption.FilterType),"Actual native quality click filters every grouped row to the original saved inventory.");
        var propSort=filter.GetComponentsInChildren<TreasureSortGroupItem>(true).Single(item=>item.SortType==TreasureSortType.Prop&&item.gameObject.activeInHierarchy);
        ClickTab(propSort.GetComponent<WorldTabItem>());yield return null;
        Require(Field<TreasureSortType>(tab,"mSortType")==TreasureSortType.Prop,"Actual original sort tab changes the page's grouping mode.");
        bool reverse=Field<bool>(tab,"mIsReverse");Click(propSort.ReverseBtn);yield return null;
        Require(Field<bool>(tab,"mIsReverse")!=reverse,"Actual reverse button reaches the original sort callback.");
        Capture("07-native-element-filter-dialog");
        Click(filter.ResetFilterBtn);yield return null;Require(filter.FilterResult.Count==0,"Original reset button restores all source qualities.");
        Click(filter.CloseBtn);yield return new WaitForSeconds(.35f);
        Require(!filter.FilterSortDialog.activeSelf,"Original close button closes its filter dialog.");
        Show(TreasureTabCatalog.Water);yield return null;yield return null;
        Require(Field<GameObject>(tab,"mEmptyTip").activeSelf&&Label(Field<WorldMultiLanguageText>(tab,"mOwnCountText"))=="0","Empty original element shows its authored acquisition hint and zero owned count.");
        Capture("08-native-empty-element");
        var gotoButton=Field<Button>(tab,"mGotoBtn");
        limited.Add(TreasureElementFunction.ChestGacha);Click(gotoButton);Require(errors==1145&&gacha==0,"Original gacha function-limit branch is preserved.");
        limited.Clear();disabled=true;Click(gotoButton);Require(errors==53816&&gacha==0,"Original server-disabled SkillGacha branch is preserved.");
        disabled=false;Click(gotoButton);Require(gacha==1,"Original enabled gacha button calls its required window owner.");
        Show(TreasureTabCatalog.Wind);yield return null;yield return null;
        Click(Field<Button>(tab,"mFastActiveBtn"));yield return null;yield return null;
        Require(selected.All(id=>icons.GetState(icons.GetItemById(id)).Active)&&failed==0,"Actual one-click button durably activates the current element.");
        Require(!Field<Button>(tab,"mFastActiveBtn").gameObject.activeInHierarchy,"Committed refresh updates the original fast-operation state.");
        Capture("09-native-element-after-batch-activation");
        int promoted=selected.First(id=>rules.GetTreasure(id).StarMax>=2&&rules.GetTreasure(id).TreasurePieceId>0);
        var costs=new OfflineTreasureCostRules(rules,id=>config.GetItem(id).Quality);var budget=costs.GetUpgradeMaterials(promoted,0,1);
        foreach(var fee in costs.GetUpgradeMaterials(promoted,1,2)){budget.TryGetValue(fee.Key,out long amount);budget[fee.Key]=amount+fee.Value;}
        Require(profile.ApplyInventoryTransaction("element-tab-promotion-budget",next=>{
            foreach(var fee in budget.Where(row=>row.Key>0)){
                var stack=next.Player.Inventory.FirstOrDefault(row=>row.ItemId==fee.Key);
                if(stack==null)next.Player.Inventory.Add(new OfflineItemStack{ItemId=fee.Key,Count=fee.Value});else stack.Count+=fee.Value;
            }
        }).IsApplied,"Persist exact fees for two ordinary promotions.");
        icons.Synchronize();tab.Hide();Show(TreasureTabCatalog.Wind);yield return null;yield return null;
        Require(Field<Button>(tab,"mFastPromotionBtn").gameObject.activeInHierarchy,"Original qualification exposes one-click promotion after reopening with materials.");
        Click(Field<Button>(tab,"mFastPromotionBtn"));yield return null;yield return null;
        Require(icons.GetState(icons.GetItemById(promoted)).Star==2&&failed==0,"Native one-click promotion repeats the same item until its supplied materials run out.");
        int promotedRow=Enumerable.Range(0,scroll.totalCount).First(index=>tab.MultiLayerItemPanel.GetItemLayerInfoByIndex(index) is SetMultiLayerItemInfo set&&set.ItemIds.Contains(promoted));
        scroll.ScrollToCellWithinTime(promotedRow,.2f);yield return new WaitForSeconds(.3f);
        var promotedIcon=root.GetComponentsInChildren<ItemIconTreasurePanel>(true).First(icon=>icon.gameObject.activeInHierarchy&&icon.myInfo?.ClassId==promoted);
        Require(Field<TreasureStarInfo>(promotedIcon,"myStarInfo").gameObject.activeInHierarchy,"The promoted item's original star display is visible in its recycled native row.");
        Capture("10-native-element-after-batch-promotion");
        tab.Hide();yield return null;
        int hidden=DelegateCount(icons,"OnTreasureRefresh");
        Show(TreasureTabCatalog.Wind);yield return null;tab.Hide();yield return null;
        Require(DelegateCount(icons,"OnTreasureRefresh")==hidden,"Repeated native close/reopen leaves no extra player listeners.");
        Object.Destroy(host);yield return null;service.Dispose();slotServices.Dispose();panel.Dispose();binding.Dispose();iconFactory.Dispose();
        var cold=OfflineMainlineProgressSession.OpenCharacter(profiles,slot);
        Require(selected.All(id=>cold.Save.Player.CharacterProperties.Treasures.Any(row=>row.ClassId==id&&row.Active)),"Native batch activation survives cold save reopen.");
        Require(cold.Save.Player.CharacterProperties.Treasures.Single(row=>row.ClassId==promoted).Star==2,"Native repeated promotion survives cold save reopen.");
        ProfessionPropertyBindings.Current=previousProps;ItemFilterListText.Formatter=null;
    }
    private static int DelegateCount(object owner,string name)=>((Delegate)owner.GetType().GetField(name,BindingFlags.Instance|BindingFlags.NonPublic).GetValue(owner))?.GetInvocationList().Length??0;
}
