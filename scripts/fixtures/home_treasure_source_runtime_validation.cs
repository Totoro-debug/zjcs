using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.HomeUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Offline.TreasureUI;
using Zjcs.Official.HomeExperienceRules;
using Zjcs.Official.ItemDetailUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Presentation.Home;

public static partial class TreasureDetailNativeValidation
{
    static IEnumerator CheckSceneSourceBindings(ProfileSlotCatalog profiles,string slot,string saveRoot)
    {
        var catalog=OfflineItemSourceCatalog.LoadTreasures();
        var navigation=new List<OfflineItemSourceNavigation>();string limit=null;object[] limitArgs=null;
        int? localSeason=null;
        var bindings=home.CreateTreasureItemSourceBindings(navigation.Add,(key,args)=>{limit=key;limitArgs=args;},()=>localSeason);
        var services=Field<IOfflineTreasureItemSourceServices>(bindings,"services");
        CheckSharedPoolConditions(services);
        var sourcePools=Field<List<TreasureGachaSeries>>(services,"series");
        string saveFile=Path.Combine(profiles.GetSlotDirectory(slot),"city-save.json");byte[] before=File.ReadAllBytes(saveFile);
        foreach(int id in catalog.ItemIds){
            var rows=bindings.Sources(id);var original=catalog.GetSources(id);
            Require(rows.Count==original.Count,"Real home binds every original treasure/fragment source row.");
            for(int index=0;index<rows.Count;index++) {
                Require((int)rows[index].Type==(int)original[index].Type&&!rows[index].Hidden,"Real home preserves original source order and current visibility.");
                Require(rows[index].Navigate!=null&&rows[index].BroadcastLimit!=null,"Every native row has a real enclosing navigation/message owner.");
            }
        }
        Require(before.SequenceEqual(File.ReadAllBytes(saveFile)),"Reading the complete real home source directory never writes the role.");
        var rankFour=(int)((SubRank[])Enum.GetValues(typeof(SubRank))).First(value=>(int)value.ToRank()==4);
        Require(home.Profile.ApplyInventoryTransaction("source-scene:personal-season",next=>{
            next.Player.SubRank=rankFour;next.Player.Rank=4;
        }).IsApplied,"Persist an actual personal-rank transition in the isolated role.");
        string slotData=JsonUtility.ToJson(home.Profile.Save.Player.CharacterProperties.TreasureSlots);
        var slotQuery=home.TreasureTips.Slots.CurrentLevelSnapshot(DateTimeOffset.UtcNow.ToUnixTimeSeconds());
        Require((int)slotQuery.Rank==4&&(int)slotQuery.MyPlanesRank==home.Profile.Save.Player.CharacterProperties.TreasurePlaneRank,
            "Slot queries retain independent personal and manual world ranks.");
        Require(slotData==JsonUtility.ToJson(home.Profile.Save.Player.CharacterProperties.TreasureSlots),"A personal rank above the world stage cannot rewrite slot history during a query.");
        Require(services.Player.ArenaAwardSeasonId==1,"An unimplemented local season uses the actual official personal mapping: rank four maps to season one.");
        localSeason=7;Require(services.Player.ArenaAwardSeasonId==7,"The scene prefers the local season owner over the personal mapping.");
        localSeason=0;Require(services.Player.ArenaAwardSeasonId==0,"An implemented zero local season is retained.");localSeason=null;
        var preciousId=catalog.ItemIds.First(id=>catalog.GetSources(id).Any(row=>row.Type==Zjcs.Official.ItemSources.ItemSourceType.PreciousChestGacha)
            &&sourcePools.First().ChestGachaItems.Contains(id));
        var precious=bindings.Sources(preciousId).First(row=>row.Type==ItemSourceType.PreciousChestGacha);
        Require(precious.Limited,"Initial real home source requires ownership of its original chest furniture.");
        precious.BroadcastLimit();Require(limit=="ItemInfoDialog.Limit.ChestGacha","The actual home row forwards the original captured locked message.");
        int chest=services.Tables.ChestGachaItemId;
        Require(home.Profile.ApplyInventoryTransaction("source-scene:own-chest",next=>{
            next.Player.Inventory.Add(new OfflineItemStack{ItemId=chest,Count=1});
        }).IsApplied,"Persist the exact original chest furniture item in the isolated inventory.");
        precious=bindings.Sources(preciousId).First(row=>row.Type==ItemSourceType.PreciousChestGacha);
        Require(services.Player.HasItem(chest,1)&&precious.Limited,"Furniture ownership alone does not bypass the original pool's map-unlock condition.");
        Require(home.Profile.ApplyInventoryTransaction("source-scene:unlock-source-map",next=>{
            next.Player.UnlockedMapClassIds.Add(sourcePools.First().MapClassId);
        }).IsApplied,"Persist the original pool's actual map prerequisite.");
        precious=bindings.Sources(preciousId).First(row=>row.Type==ItemSourceType.PreciousChestGacha);
        Require(!precious.Limited,"A successful real inventory transaction immediately updates source eligibility through the same scene owner.");
        precious.Navigate(null,3);var request=navigation.Last();
        Require(request.Type==OfflineItemSourceNavigateType.ChestGachaPanel&&request.HasChestParameters
            &&request.ChestGachaId==sourcePools.First().ChestGachaId&&request.SourceItemId==preciousId,
            "Actual source query resolves the first available official pool and exact item identity.");
        int worldId=catalog.ItemIds.First(id=>catalog.GetSources(id).Any(row=>row.Type==Zjcs.Official.ItemSources.ItemSourceType.WorldExploreTreasure)
            &&!services.Player.RegionIsActived(catalog.GetDropRegion(id).MapClassId,catalog.GetDropRegion(id).Region));
        var region=catalog.GetDropRegion(worldId);
        Require(bindings.Sources(worldId).First(row=>row.Type==ItemSourceType.WorldExploreTreasure).Limited,"A real inactive map region limits its treasure source.");
        var regionIds=OfficialCurrentHomeRuleAssetCatalog.LoadDefault().Rows("map_region")
            .Where(row=>Convert.ToInt32(row["ClassId"])==region.MapClassId).Select(row=>Convert.ToInt32(row["Region"])).ToArray();
        var initialized=home.Profile.InitializeMap(region.MapClassId,regionIds);
        Require(initialized.IsApplied||initialized.Status==ProgressionResultStatus.Unchanged,"Initialize the real map with its complete original region coverage: "+initialized.Message);
        var activated=home.Profile.ApplyInventoryTransaction("source-scene:activate-region",next=>{
            if(!next.Player.UnlockedMapClassIds.Contains(region.MapClassId))next.Player.UnlockedMapClassIds.Add(region.MapClassId);
            next.World.ActivatedGoddessRegions.Add(new OfflineMapRegionKey{MapClassId=region.MapClassId,Region=region.Region});
        });
        Require(activated.IsApplied,"Persist actual map activation in the isolated world: "+activated.Status+" "+activated.Message);
        var world=bindings.Sources(worldId).First(row=>row.Type==ItemSourceType.WorldExploreTreasure);
        Require(!world.Limited&&((CultureTextArg)world.DescriptionArguments.Single()).KeyOrText==region.NameKey,"The live source reads actual map activation and original region-name identity.");
        world.Navigate(null,0);Require(navigation.Last().MapClassId==region.MapClassId&&navigation.Last().MapRegion==region.Region,"The scene forwards the exact original drop region.");
        foreach(int id in catalog.ItemIds.Where(id=>catalog.GetSources(id).Any(row=>row.Type==Zjcs.Official.ItemSources.ItemSourceType.Navigate))) {
            bindings.Sources(id).First(row=>row.Type==ItemSourceType.Navigate).Navigate(null,0);
            Require(navigation.Last().Type==OfflineItemSourceNavigateType.NavigateKey&&!string.IsNullOrEmpty(navigation.Last().NavigateKey),"Original activity keys resolve through the verified current navigation table.");
        }
        byte[] saved=File.ReadAllBytes(saveFile);yield return Capture("18-home-source-runtime");
        home.Close();home=null;yield return null;
        home=HomeFeatureRuntime.BeginWithNativePointer(slot,saveRoot,null,new Pointer());home.TutorialAutoStartEnabled=false;
        for(int index=0;index<12;index++)yield return null;
        // The home entry independently performs its real automatic NPC/state initialization.
        // Measure source reconstruction after that owner has completed its initialization.
        saved=File.ReadAllBytes(saveFile);
        var restored=home.CreateTreasureItemSourceBindings(navigation.Add,(key,args)=>{limit=key;limitArgs=args;});
        var restoredServices=Field<IOfflineTreasureItemSourceServices>(restored,"services");
        Require(restoredServices.Player.ArenaAwardSeasonId==1&&!restored.Sources(worldId).First(row=>row.Type==ItemSourceType.WorldExploreTreasure).Limited,
            "Cold home restore retains personal season mapping and actual region activation.");
        Require(!restored.Sources(preciousId).First(row=>row.Type==ItemSourceType.PreciousChestGacha).Limited,"Cold home restore retains original furniture ownership for source eligibility.");
        Require(saved.SequenceEqual(File.ReadAllBytes(saveFile)),"Cold source reconstruction does not rewrite the role or invent a season record.");
    }
    static void CheckSharedPoolConditions(IOfflineTreasureItemSourceServices services)
    {
        var current=Field<List<TreasureGachaSeries>>(services,"series");
        var conditions=Field<Dictionary<int,TreasureCondition>>(services,"poolConditions");
        DateTime now=new DateTime(2030,1,2,12,0,0,DateTimeKind.Local);
        foreach(bool legacy in new[]{false,true}) {
            var series=legacy?home.TreasureGachaCatalog.Series:current.ToArray();
            Func<int,TreasureCondition> read=id=>legacy?home.TreasureGachaCatalog.Condition(id):conditions.TryGetValue(id,out var row)?row:null;
            var reference=new TreasureGachaConditionReference(read);
            foreach(int rank in new[]{0,1,4,5,8,12,16})foreach(int days in new[]{-1,0,1,30,31,32,60,61})
                foreach(bool maps in new[]{false,true})foreach(bool recorded in new[]{false,true}) {
                    long created=new DateTimeOffset(now.Date.AddDays(-days)).ToUnixTimeSeconds();
                    var player=new OfflinePlayerProgress {Rank=rank,UnlockedMapClassIds=maps?series.Select(row=>row.MapClassId).Distinct().ToList():new List<int>(),
                        RankUnlockTimes=recorded?Enumerable.Range(1,16).Select(id=>new OfflineRankUnlockTime {Rank=id,UnixSeconds=created+3600}).ToList():new List<OfflineRankUnlockTime>()};
                    foreach(var row in series) {
                        bool actual=OfflineTreasureGachaPoolConditions.IsSeriesOpen(row,player,now,created,read,out var next);
                        bool expected=reference.IsSeriesOpen(row,player,now,created,out var expectedNext);
                        Require(actual==expected&&next==expectedNext,"Shared pool eligibility and next-open time retain the unchanged local predicate for both source versions.");
                        actual=OfflineTreasureGachaPoolConditions.IsSeriesPreview(row,player,now,created,read,out var preview);
                        expected=reference.IsSeriesPreview(row,player,now,created,out var expectedPreview);
                        Require(actual==expected&&preview==expectedPreview,"Shared pool preview boundaries retain the unchanged local predicate.");
                    }
                    Require(OfflineTreasureGachaPoolConditions.RankDays(player,rank,now,created)==reference.RankDays(player,rank,now,created),
                        "Shared rank-day lookup retains recorded time, creation fallback and future-time behavior.");
                }
        }
    }
}
