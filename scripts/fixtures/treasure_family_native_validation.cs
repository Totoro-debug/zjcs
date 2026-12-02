using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Offline.HomeCurrencyUI;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.HomeUI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Offline.TreasureUI;
using Zjcs.Official.HomeHudUI;
using Zjcs.Official.HomePlayerInfoUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TreasureDetailUI;
using Zjcs.Official.TreasurePromoteUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Object = UnityEngine.Object;

public static partial class TreasureDetailNativeValidation
{
    static void ClickFamilyTab(WorldTabItem tab)
    {
        Canvas.ForceUpdateCanvases();
        var rect=(RectTransform)tab.transform;var canvas=tab.GetComponentInParent<Canvas>();
        Require(tab&&tab.isActiveAndEnabled&&tab.interactable,"The actual original cultivation tab is interactive.");
        var point=RectTransformUtility.WorldToScreenPoint(canvas.renderMode==RenderMode.ScreenSpaceOverlay?null:canvas.worldCamera,
            rect.TransformPoint(rect.rect.center));
        var input=new PointerEventData(EventSystem.current){position=point,button=PointerEventData.InputButton.Left};
        var hits=new List<RaycastResult>();EventSystem.current.RaycastAll(input,hits);
        Require(hits.Count>0&&ExecuteEvents.GetEventHandler<IPointerClickHandler>(hits[0].gameObject)==tab.gameObject,
            "The actual original cultivation tab wins the pointer raycast.");
        ExecuteEvents.ExecuteHierarchy(hits[0].gameObject,input,ExecuteEvents.pointerDownHandler);
        ExecuteEvents.ExecuteHierarchy(hits[0].gameObject,input,ExecuteEvents.pointerUpHandler);
        ExecuteEvents.ExecuteHierarchy(hits[0].gameObject,input,ExecuteEvents.pointerClickHandler);
    }
    static IEnumerator FamilyReady(OfflineTreasurePromoteWindowView view)
    {
        float end=Time.realtimeSinceStartup+30;
        while((!view||!view.Window||view.Window.State!=WorldPopupWindow.EState.Show)&&Time.realtimeSinceStartup<end)yield return null;
        Require(view&&view.Panel&&view.Window.State==WorldPopupWindow.EState.Show,"The actual child cultivation window completes its original show animation.");
        yield return null;
    }
    static IEnumerator CheckNativeFamily(OfflineMainlineProgressSession profile,ProfileSlotCatalog profiles,string slot,
        OfflineTreasureCatalog rules,OfflineTreasurePropertyCatalog tables,OfflineTreasurePropertyPlayer player,IProfessionPropertyBindings properties,
        OfflineTreasureDetailConfiguration config,OfflineTreasureTipService tips,OfflineTreasureSlotService slots,
        OfflineTreasureIconServices icons,OfflineHomeCurrencyWindows windows,OfflineHomeCurrencyWindowBindings common,
        Func<OfflineTreasureDetailWindowView,OfflineTreasureDetailWindowContext> originalContext,int ordinary,string saveFile)
    {
        var costs=new OfflineTreasureCostRules(rules,id=>config.GetItem(id).Quality);
        var needed=costs.GetUpgradeMaterials(ordinary,0,1);
        Require(profile.ApplyInventoryTransaction("family-window:seed",next=>{
            next.Player.CharacterProperties.Treasures.Single(row=>row.ClassId==ordinary).Star=0;
            foreach(var fee in needed) {
                var row=next.Player.Inventory.FirstOrDefault(item=>item.ItemId==fee.Key);
                if(row==null)next.Player.Inventory.Add(new OfflineItemStack{ItemId=fee.Key,Count=fee.Value+5});
                else row.Count=Math.Max(row.Count,fee.Value+5);
            }
        }).IsApplied,"Persist actual source costs and a nonmaximum owned relic for the parent/child flow.");
        icons.Synchronize();
        var assets=OfflineTreasurePromoteAssets.LoadDefault();var detailAssets=OfflineTreasureDetailAssets.LoadDefault();
        var imageCatalog=ScriptableObject.CreateInstance<OfflineProfessionImageCatalog>();
        imageCatalog.Entries=detailAssets.Images.Entries.Concat(assets.Images.Entries).GroupBy(row=>row.Path)
            .Select(rows=>rows.First()).GroupBy(row=>row.AssetGuid).Select(rows=>rows.First()).ToArray();
        var images=new OfflineProfessionImageResourceLoader(imageCatalog);
        var language=new OfflinePartnerLocalizationService(new TextAsset(JsonUtility.ToJson(new LanguageDocument{
            texts=config.Texts.Select(row=>new LanguageRow{key=row.Key,text=row.Value})
                .Concat(detailAssets.Suit.Texts.Select(row=>new LanguageRow{key=row.Key,text=row.Value}))
                .Concat(assets.Texts.Select(row=>new LanguageRow{key=row.Key,text=row.Value}))
                .GroupBy(row=>row.key).Select(rows=>rows.Last()).ToArray()})));
        LanguageManager.Initialize(language);
        var audio=ScriptableObject.CreateInstance<OfflineProfessionAudioCatalog>();
        var native=JObject.Parse(File.ReadAllText(Path.Combine(Work,"promote-native.json")));
        audio.Events=((JObject)native["audio"]).Properties().Select(row=>new OfflineProfessionAudioCatalog.Entry{
            EventId=(uint)row.Value["event"]["id"],Clip=AssetDatabase.LoadAssetAtPath<AudioClip>(AssetDatabase.GUIDToAssetPath((string)row.Value["pointer"]["guid"]))}).ToArray();
        Require(audio.Events.All(row=>row.Clip&&row.Clip.samples>0),"Child window feedback uses the actual original decoded cultivation PCM.");
        var sound=new GameObject("Native treasure family sound").AddComponent<OfflineProfessionSoundHost>();sound.Bind(audio);
        var info=(IHomePlayerInfoBindings)Field<object>(home.Hud,"nativePlayerServices");
        var catalog=Field<OfficialHomeTopBarAssetCatalog>(home.Hud,"nativeCurrencyCatalog");
        var currency=Field<OfflineHomeCurrencyPlayer>(home.Hud,"nativeCurrencyPlayer");
        var attachments=Field<ItemIconAttachmentManager>(home.PartnerGiftBindings,"attachments");
        using var pieces=new OfflineTreasurePieceDialogServices(tips.Cultivation,rules,config,profile,icons,catalog.ItemId(PlayerItemType.Money),
            result=>throw new InvalidOperationException("Unexpected family merge failure: "+result.Message));
        OfflineTreasureWindowGroup family=null;OfflineTreasurePromoteWindowView child=null;
        OfflineTreasurePromoteServices services=null;int childInitialized=0;
        OfflineTreasureDetailWindowContext Detail(OfflineTreasureDetailWindowView owner)
        {
            var ctx=originalContext(owner);ctx.Pieces=pieces;
            ctx.CreateServices=suits=>new OfflineTreasureDetailServices(tables,player,icons,tips.Cultivation,slots,rules,config,suits,
                ()=>0,()=>info.PlanesRank,rank=>string.Format(config.TextValue("ui_blessing_player_level_tip_2"),info.GetSeasonNameByRank(rank)),
                windows.Close,(parent,item,complete)=>child=family.OpenPromote(item,complete),
                code=>throw new InvalidOperationException("Unexpected family source error: "+code),
                result=>throw new InvalidOperationException("Unexpected family cultivation failure: "+result.Message));
            return ctx;
        }
        OfflineTreasurePromoteWindowContext Promote(OfflineTreasurePromoteWindowView owner)
        {
            var items=new OfflineSceneItemIconContext(home.PartnerGiftBindings,((IProfessionItemIconContext)home.PartnerGiftBindings).Config,icons,config.GetItem,
                (prefab,parent,flags)=>owner.Instantiate(prefab,parent),
                (item,parent,required,ready)=>throw new InvalidOperationException("Unexpected material detail click in the family flow."),
                (item,parent,required,ready)=>throw new InvalidOperationException("Unexpected material info click in the family flow."));
            return new OfflineTreasurePromoteWindowContext {
                Configuration=config,Properties=properties,Images=images,Items=items,Attachments=attachments,Icons=icons,
                Pages=new OfflineTreasurePageServices(slots,icons),CommonUseItem=home.PartnerGiftBindings,Windows=windows,
                CurrencyCatalog=catalog,CurrencyPlayer=currency,Sound=sound,Font=OfflineHomeHudAssets.LoadDefault().defaultFont,PostSound=common.PostSound,
                Initialized=root=>childInitialized++,
                CreateServices=view=>services=new OfflineTreasurePromoteServices(profile,tips,slots,rules,config,tables,player,icons,images,
                    view.Materials,view.UseItemBindings,windows,()=>0,
                    code=>throw new InvalidOperationException("Unexpected family source error: "+code),
                    result=>throw new InvalidOperationException(result.Message),result=>throw new InvalidOperationException(result.Message),
                    view.PopupAwakeMaterials,view.InstantiateMaterialRow,text=>throw new InvalidOperationException("Unexpected family message: "+text),view.ScheduleResponse),
                BindNativeTree=root=>{foreach(var button in root.GetComponentsInChildren<HomeIntroductionPopBtn>(true))button.Configure(info);}
            };
        }
        using(family=new OfflineTreasureWindowGroup(home,windows,Detail,Promote)) {
            var parent=family.OpenDetail(ordinary,true,true);yield return Ready(parent);
            Click(Field<Button>(parent.Panel,"mTrainOpBtn"));yield return FamilyReady(child);
            float end=Time.realtimeSinceStartup+15;
            while(parent&&parent.Content&&Time.realtimeSinceStartup<end)yield return null;
            Require((!parent||!parent.Content)&&childInitialized==1&&family.Count==1&&windows.WindowCount==1&&child.Panel.ItemData.Id==ordinary,
                "Actual detail training closes its parent after child Init and preserves item identity and window ownership.");
            yield return Capture("11-detail-training-child");
            ClickFamilyTab(Field<WorldTabGroup>(child.Panel,"mToggleGroup").GetTabItem(1));yield return new WaitForSeconds(.7f);
            Require(Field<TreasureUpgradePanel>(child.Panel,"mTreasureUpgradePanel").gameObject.activeInHierarchy,
                "The native tab click activates the actual star-upgrade page.");
            yield return Capture("11b-detail-upgrade-before-click");
            services.GetUpgradeMaterials(ordinary,true,services.CanUseCommonMaterial(ordinary),out var fees);
            var before=fees.Where(row=>row.Key>0).ToDictionary(row=>row.Key,row=>profile.InventoryCount(row.Key));
            Click(Field<Button>(Field<TreasureUpgradePanel>(child.Panel,"mTreasureUpgradePanel"),"mUpgradeBtn"));
            yield return new WaitForSeconds(.7f);
            Require(icons.GetState(icons.GetItemById(ordinary)).Star==1,"The child opened by the actual parent commits a real source star upgrade.");
            foreach(var fee in fees.Where(row=>row.Key>0))Require(profile.InventoryCount(fee.Key)==before[fee.Key]-fee.Value,"Child upgrade debits the original fee.");
            yield return Capture("12-detail-upgrade-result");child.Close();end=Time.realtimeSinceStartup+15;
            while(family.Count>0&&Time.realtimeSinceStartup<end)yield return null;
            Require(family.Count==0&&windows.WindowCount==0,"Closing the child releases the original hide animation, mask and complete view lifetime.");
            var piece=family.OpenPiece(tips.Cultivation.GetPieceIdByTreasureId(ordinary),true);yield return PieceReady(piece);
            Click(piece.PiecePanel.TrainBtn);yield return FamilyReady(child);
            Require(piece&&piece.Content&&childInitialized==2&&family.Count==2&&windows.WindowCount==2,
                "Actual fragment training preserves its originating window while opening the real cultivation child.");
            yield return Capture("13-piece-training-child");
            services.PopupAwakeMaterials(panel=>{panel.ItemData=icons.GetItemById(ordinary);panel.SelectItems=new Dictionary<int,long>();});
            yield return new WaitForSeconds(.7f);Require(windows.WindowCount==3,"The same native family owns the real nested awakening-material popup.");
            yield return Capture("14-family-awake-child");byte[] saved=File.ReadAllBytes(saveFile);
            family.Dispose();end=Time.realtimeSinceStartup+15;
            while((family.Count>0||windows.WindowCount>0)&&Time.realtimeSinceStartup<end)yield return null;
            Require(family.Count==0&&windows.WindowCount==0,"Scene disposal waits for all native child windows and nested material ownership to release.");
            Require(saved.SequenceEqual(File.ReadAllBytes(saveFile)),"Closing a native window family cannot write the real role.");
        }
        Require(OfflineMainlineProgressSession.OpenCharacter(profiles,slot).Save.Player.CharacterProperties.Treasures.Single(row=>row.ClassId==ordinary).Star==1,
            "Cold restore retains the actual upgrade performed through parent-to-child navigation.");
        Object.Destroy(sound.gameObject);Object.Destroy(audio);Object.Destroy(imageCatalog);
    }
}
