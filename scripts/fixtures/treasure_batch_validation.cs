using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.TreasureCultivation;
using O=TreasureOracle;

public static partial class TreasureCultivationValidation
{
    private static List<(int, int)> BatchOracle(int element, bool promote, JToken[] order, out Dictionary<int,long> payment)
    {
        SyncTransactionOracle();payment=new Dictionary<int,long>();var changed=new List<(int,int)>();
        var transitions=new O.OriginalTreasureStateTransitions();
        foreach(var definition in order.Where(row=>(int)row["ElementType"]==element))
        {
            int id=(int)definition["ClassId"],count=0;
            bool owned=original.GetItemAmount(id)>=1;
            while(true)
            {
                var item=original.GetItemById(id);
                Dictionary<int,long> requested;
                int error;
                if(promote)
                {
                    if(item?.State==null||item.State.Star>=catalog.GetTreasure(id).UpgradeMaxStar)break;
                    error=O.OriginalTreasureHelper.GetTreasureNextLevelUpgradeMaterial(id,original,true,false,out requested);
                    if(error==0)error=O.OriginalTreasureHelper.CanTreasureUpgrade(id,requested,original,false,false);
                }
                else if(owned)
                {
                    error=O.OriginalTreasureHelper.CanActivateTreasure(id,original);
                    requested=error==0?O.Parsers.Instance.TreasureUpgradeInfoParser.Get(item.Info.Quality,item.State.Star).Materials:null;
                }
                else
                {
                    error=O.OriginalTreasureHelper.CanMergeTreasure(id,original);
                    requested=error==0?O.Parsers.Instance.TreasureUpgradeInfoParser.GetMergeMaterials(id):null;
                }
                if(error!=0)break;
                var debit=O.OriginalTreasureHelper.GetTreasureUpgradeMaterial(new Dictionary<int,long>(requested),false,original);
                foreach(var row in debit)
                {
                    original.Items[row.Key].Count-=row.Value;
                    payment[row.Key]=(payment.TryGetValue(row.Key,out long value)?value:0)+row.Value;
                }
                if(promote){transitions.UpgradeTreasureStarWithoutNortify(item);count++;continue;}
                if(!owned)
                {
                    item=new O.PlayerItemDataWrap{Id=id,Count=1,Info=O.Parsers.Instance.ItemInfoParser.Get(id),
                        State=new O.PlayerItemParamTreasureWrap{Star=0,HitCount=catalog.GetTreasure(id).InitialHitCount}};
                    original.Items[id]=item;
                }
                transitions.TreasureActivateWithoutNortify(item);count=1;break;
            }
            if(count>0)changed.Add((id,promote?count:0));
        }
        return changed;
    }

    private static void CheckBatches(ProfileSlotCatalog slots,string slot)
    {
        const long now=1700000000;
        string saveFile=Path.Combine(slots.GetSlotDirectory(slot),"city-save.json");
        var order=JObject.Parse(Resources.Load<TextAsset>("Treasure/treasure-panel-catalog").text)["Items"]
            .Where(row=>(int)row["ItemType"]==305).ToArray();
        var live=new OfflineTreasureService(profile,catalog,ReadItem,(ITreasureCultivationPlayer player,ref Dictionary<int,long> costs,Dictionary<int,long> needed)=>
            {throw new InvalidOperationException("Batch must never invoke material automatic merge.");});
        var events=new List<string>();var refreshed=new Dictionary<int,TreasureItem>();
        List<(int,int)> expected=null;string pendingReceipt=null;
        live.OnTreasureActive+=_=>throw new InvalidOperationException("Original batch activation has no single-item Active notification.");
        live.OnTreasureUpgradeStar+=(_,__,___)=>throw new InvalidOperationException("Original batch promotion has no single-item UpgradeStar notification.");
        live.OnTreasureRefresh+=(item,isNew)=>{
            events.Add("refresh:"+item.Id);refreshed[item.Id]=item;
            Check(!isNew,"Original batch refresh uses isNew=false.");
            var cold=OfflineMainlineProgressSession.OpenCharacter(slots,slot);
            Check(cold.Save.Player.AppliedInventoryEventIds.Contains(pendingReceipt),"First callback observes the committed whole-batch receipt.");
            foreach(var row in expected){var saved=cold.Save.Player.CharacterProperties.Treasures.Single(value=>value.ClassId==row.Item1);
                Check(saved.Active==original.GetItemById(row.Item1).State.Active&&saved.Star==original.GetItemById(row.Item1).State.Star,
                    "Every callback sees the whole final batch on disk, including later items.");}
            Check(item.State.Star==original.GetItemById(item.Id).State.Star&&item.State.Active==original.GetItemById(item.Id).State.Active,
                "Original response wrapper contains the final durable state, with no doubled star increment.");
        };
        live.OnTreasureListChanged+=(rows,operation)=>{
            events.Add("list:"+operation);
            Check(rows.Select(row=>(row.Item1.Id,row.Item2)).SequenceEqual(expected),"Original batch list preserves item order and increment counts.");
            Check(rows.All(row=>ReferenceEquals(row.Item1,refreshed[row.Item1.Id])),"Refresh and final list use the same original item wrapper.");
        };
        int serial=0;
        void Clear(){events.Clear();refreshed.Clear();}
        void SeedBatch(int[] ids,bool promote,int scenario)
        {
            Check(profile.ApplyCharacterMutation(player=>{
                var stock=new Dictionary<int,long>();
                foreach(int material in sharedMaterialIds)stock[material]=1000000000;
                foreach(int id in ids){stock[id]=1;stock[catalog.GetTreasure(id).TreasurePieceId]=scenario==1?0:1000000000;}
                if(!promote)stock.Remove(ids[1]);
                // Keep a material-rich different element: it must never be included.
                int other=(int)order.First(row=>(int)row["ElementType"]!=(int)order.First(row=>(int)row["ClassId"]==ids[0])["ElementType"])["ClassId"];
                stock[other]=1;stock[catalog.GetTreasure(other).TreasurePieceId]=1000000000;
                player.Inventory=stock.Select(row=>new OfflineItemStack{ItemId=row.Key,Count=row.Value}).ToList();
                player.CharacterProperties.Treasures=ids.Where(id=>stock.ContainsKey(id)).Concat(new[]{other}).Select((id,index)=>new OfflineCharacterTreasure{
                    ClassId=id,Active=promote||id==other,Star=promote&&scenario==2?catalog.GetTreasure(id).UpgradeMaxStar:0,
                    HitCount=37,Level=7,BaseLevel=5}).ToList();
            }).IsApplied,"Seed actual isolated batch role.");
        }
        void RunBatch(int element,bool promote,bool failWrite=false)
        {
            Clear();profile.Reload();pendingReceipt="treasure:batch:"+(serial++);
            expected=BatchOracle(element,promote,order,out var costs);
            var before=File.ReadAllBytes(saveFile);string beforeState=JsonConvert.SerializeObject(profile.Save);
            int receipts=profile.Save.Player.AppliedInventoryEventIds.Count;
            if(failWrite)Directory.CreateDirectory(saveFile+".tmp");
            TreasureCultivationResult result;
            try{result=promote?live.FastPromoteTreasures(element,pendingReceipt,now):live.FastActivateTreasures(element,pendingReceipt,now);}
            finally{if(failWrite)Directory.Delete(saveFile+".tmp");}
            if(failWrite)
            {
                Check(expected.Count>1&&result.Status==ProgressionResultStatus.InvalidState,"Real filesystem failure rejects a multi-item batch.");
                Check(File.ReadAllBytes(saveFile).SequenceEqual(before)&&JsonConvert.SerializeObject(profile.Save)==beforeState&&events.Count==0,
                    "Whole batch rolls back debits, grants, all parameters, receipt and notifications.");
                result=promote?live.FastPromoteTreasures(element,pendingReceipt,now):live.FastActivateTreasures(element,pendingReceipt,now);
            }
            if(expected.Count==0)
            {
                Check(result.Status==ProgressionResultStatus.Unchanged&&events.Count==0&&File.ReadAllBytes(saveFile).SequenceEqual(before),
                    "No eligible item does not save, create a receipt or emit success notifications.");return;
            }
            Check(result.IsApplied&&CostText(result.Costs.ToDictionary(row=>row.Key,row=>row.Value))==CostText(costs),"Batch debit order and totals agree with original check/cost methods.");
            Check(profile.Save.Player.AppliedInventoryEventIds.Count==receipts+1,"Only one transaction receipt is committed for all items and all stars.");
            Check(events.SequenceEqual(expected.Select(row=>"refresh:"+row.Item1).Concat(new[]{"list:"+(promote?TreasureOperationType.Promotion:TreasureOperationType.Active)})),
                "Exact original refresh-then-list response order.");
            foreach(var stack in original.Items.Values)
                Check(profile.InventoryCount(stack.Id)==stack.Count,"Actual inventory agrees with the original-method scheduler: "+stack.Id);
            foreach(var row in expected)
            {
                var saved=profile.Save.Player.CharacterProperties.Treasures.Single(value=>value.ClassId==row.Item1);
                Check(saved.HitCount==original.GetItemById(row.Item1).State.HitCount,"Batch preserves existing hits or initializes merged task/non-task hits.");
                if(promote)Check(saved.Star<=catalog.GetTreasure(row.Item1).UpgradeMaxStar,"Batch never enters awakening.");
            }
            var after=File.ReadAllBytes(saveFile);Clear();
            var cold=OfflineMainlineProgressSession.OpenCharacter(slots,slot);var restored=new OfflineTreasureService(cold,catalog,ReadItem);
            var replay=promote?restored.FastPromoteTreasures(element,pendingReceipt,now):restored.FastActivateTreasures(element,pendingReceipt,now);
            Check(replay.Status==ProgressionResultStatus.Unchanged&&events.Count==0&&File.ReadAllBytes(saveFile).SequenceEqual(after),"Cold batch receipt replay never debits or saves twice.");
        }
        foreach(int element in catalog.Settings.TreasureSlotElementTypes)
        {
            var selected=order.Where(row=>(int)row["ElementType"]==element).GroupBy(row=>new{Quality=(int)row["Quality"],Special=catalog.GetTreasure((int)row["ClassId"]).LimitUseCommonMaterial})
                .Select(group=>(int)group.First()["ClassId"]).Take(6).ToArray();
            Check(selected.Length>=3,"Selected original element has representative treasure categories.");
            foreach(bool promote in new[]{false,true})foreach(int scenario in new[]{0,1,2})
            {SeedBatch(selected,promote,scenario);RunBatch(element,promote);}
            SeedBatch(selected,false,0);RunBatch(element,false,true);
            SeedBatch(selected,true,0);RunBatch(element,true,true);
        }
        // A failed early entry must not stop a later affordable item; only its own fragments are usable.
        int currentElement=catalog.Settings.TreasureSlotElementTypes[0];
        var pair=order.Where(row=>(int)row["ElementType"]==currentElement&&!catalog.GetTreasure((int)row["ClassId"]).LimitUseCommonMaterial)
            .Take(3).Select(row=>(int)row["ClassId"]).ToArray();
        SeedBatch(pair,true,0);
        Check(profile.ApplyCharacterMutation(player=>player.Inventory.Single(row=>row.ItemId==catalog.GetTreasure(pair[0]).TreasurePieceId).Count=0).IsApplied,"Remove only the first item's fragments.");
        RunBatch(currentElement,true);
        Check(!expected.Any(row=>row.Item1==pair[0])&&expected.Any(row=>row.Item1==pair[1]&&row.Item2>1),"Skip insufficient first item and repeatedly promote a later affordable item.");
        SeedBatch(pair,true,1);
        long twoStars=O.Parsers.Instance.TreasureUpgradeInfoParser.GetUpgradeMaterials(pair[0],0,2)[catalog.GetTreasure(pair[0]).TreasurePieceId];
        Check(profile.ApplyCharacterMutation(player=>player.Inventory.Single(row=>row.ItemId==catalog.GetTreasure(pair[0]).TreasurePieceId).Count=twoStars+1).IsApplied,
            "Provide exactly two affordable stars and one leftover fragment, with abundant common fragments.");
        var otherOwner=OfflineMainlineProgressSession.OpenCharacter(slots,slot);
        Check(otherOwner.ApplyCharacterMutation(player=>player.Level+=1).IsApplied,"Another owner commits after the batch service was created.");
        int latestLevel=otherOwner.Save.Player.Level;
        RunBatch(currentElement,true);
        Check(expected.SequenceEqual(new[]{(pair[0],2)})&&profile.Save.Player.Level==latestLevel,
            "Stop on insufficient fragments after two stars, leave common fragments untouched and retain another owner's latest state.");
        Clear();var unchanged=File.ReadAllBytes(saveFile);
        Check(live.FastActivateTreasures(0,"invalid-element",now).Status==ProgressionResultStatus.InvalidState
            &&live.FastPromoteTreasures(currentElement,"",now).Status==ProgressionResultStatus.InvalidState
            &&live.FastPromoteTreasures(currentElement,"invalid-time",-1).Status==ProgressionResultStatus.InvalidState,
            "Invalid batch envelopes fail before inventory or disk mutation.");
        Check(events.Count==0&&File.ReadAllBytes(saveFile).SequenceEqual(unchanged),"Invalid envelopes do not publish batch notifications.");
    }
}
