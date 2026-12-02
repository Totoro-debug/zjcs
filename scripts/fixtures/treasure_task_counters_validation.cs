using System;
using System.IO;
using System.Linq;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.TreasureTaskRules;

namespace Zjcs.Validation.TreasureTasks
{
    public static class TreasureTaskCountersValidation
    {
        static int checks;
        static void Check(bool value,string message){checks++;if(!value)throw new InvalidOperationException(message);}
        public static void Run()
        {
            try {
                string work=Environment.GetEnvironmentVariable("ZJCS_TREASURE_TASKS_OUTPUT");
                if(string.IsNullOrEmpty(work)||!File.Exists(Path.Combine(work,".zjcs-validation.json")))throw new InvalidOperationException("Use an owned isolated workspace.");
                string root=Path.Combine(work,"task-counter-saves-"+Guid.NewGuid().ToString("N"));
                var creation=CharacterCreationOfflineService.OpenDefault(root);string slot=creation.CreateSlot();var draft=creation.OpenDraft(slot);draft.name="古遗物任务";
                Check(creation.TryCreateCharacter(slot,draft,out string error),error);
                Check(creation.TrySetInitialWeapon(slot,CharacterCreationOfflineService.SwordInitialWeaponType,out error),error);
                var slots=new ProfileSlotCatalog(root);var profile=OfflineMainlineProgressSession.OpenCharacter(slots,slot);
                string file=slots.GetProgressPath(slot);const long now=1800000000;
                var config=JObject.Parse(Resources.Load<TextAsset>("Treasure/treasure-task-data").text);
                var tasks=config["Treasures"].Where(row=>row["Data"].Type==JTokenType.Object).ToArray();
                int acquired=tasks.First(row=>row["Data"].Value<string>("_type")=="TreasureDataGetItem").Value<int>("ClassId");
                int cost=tasks.First(row=>row["Data"].Value<string>("_type")=="TreasureDataCostItem" && row["Data"].Value<int>("ItemClassId")==115).Value<int>("ClassId");
                int skill=tasks.First(row=>row["Data"].Value<string>("_type")=="TreasureData" && row["Data"].Value<int>("BlackboardDataType")==22).Value<int>("ClassId");
                var catalog=OfflineTreasureTaskCatalog.LoadDefault();var player=new OfflineTreasureTaskPlayer(()=>profile.Save.Player);
                var tree=new OfflineFruitTreeService(profile);
                Check(tree.TryRepair(4,31,true,now,"tasks:repair").IsApplied,"actual fruit tree repair");
                var collected=tree.Collect("tasks:fruit-before-owned");
                Check(collected.IsApplied && collected.CollectedCount==10,"actual original initial fruit reward");
                byte[] checkpoint=File.ReadAllBytes(file);
                Check(catalog.GetCurrentCount(acquired,player)==10 && !profile.Save.Player.CharacterProperties.Treasures.Any(row=>row.ClassId==acquired)
                    && File.ReadAllBytes(file).SequenceEqual(checkpoint),"unowned task reads full producer history without creating state or writing a save");
                Check(profile.ApplyInventoryTransaction("tasks:acquire",save=>{
                    Check(OfflineInventoryOperations.Grant(save.Player,acquired,1,now).IsApplied,"grant task treasure");
                    Check(OfflineInventoryOperations.Grant(save.Player,cost,1,now).IsApplied,"grant cost task treasure");
                }).IsApplied,"actual acquisition commits");
                Check(profile.Save.Player.CharacterProperties.Treasures.Single(row=>row.ClassId==acquired).HitCount==10,"acquisition immediately synchronizes existing history");
                Check(profile.ApplyInventoryTransaction("tasks:fund",save=>OfflineInventoryOperations.Grant(save.Player,115,100,now)).IsApplied,"fund actual material");
                Check(profile.ApplyInventoryTransaction("tasks:spend",save=>{
                    Check(OfflineInventoryOperations.ConsumeFromSource(save.Player,115,7,now,SourceOperate.TreasureLevelup).IsApplied,"actual common material debit");
                }).IsApplied,"cost and task state share one commit");
                Check(catalog.GetCurrentCount(cost,player)==7 && profile.Save.Player.CharacterProperties.Treasures.Single(row=>row.ClassId==cost).HitCount==7,
                    "successful shared debit updates original item cost query and owned progress");
                checkpoint=File.ReadAllBytes(file);
                Check(profile.ApplyInventoryTransaction("tasks:spend",save=>OfflineInventoryOperations.Consume(save.Player,115,7,now)).Status==ProgressionResultStatus.Unchanged
                    && File.ReadAllBytes(file).SequenceEqual(checkpoint) && catalog.GetCurrentCount(cost,player)==7,"receipt replay cannot duplicate debit, count or save");
                Check(!profile.ApplyInventoryTransaction("tasks:reject",save=>{
                    if(!OfflineInventoryOperations.Consume(save.Player,115,1000,now).IsApplied)throw new InvalidOperationException("insufficient");
                }).IsApplied && catalog.GetCurrentCount(cost,player)==7 && File.ReadAllBytes(file).SequenceEqual(checkpoint),"rejected mutation leaves counts and durable state intact");
                Check(tree.AdvanceTo(now+43200).IsApplied && tree.State.StoredCount==3,"produce actual later fruits");
                checkpoint=File.ReadAllBytes(file);byte[] backup=File.ReadAllBytes(file+".bak");
                Directory.CreateDirectory(file+".tmp");bool failed=false;
                try{tree.Collect("tasks:fruit-retry");}
                catch(Exception errorWhenSaving) when(errorWhenSaving is IOException || errorWhenSaving is UnauthorizedAccessException){failed=true;}
                finally{Directory.Delete(file+".tmp");}
                Check(failed && File.ReadAllBytes(file).SequenceEqual(checkpoint) && File.ReadAllBytes(file+".bak").SequenceEqual(backup)
                    && tree.State.StoredCount==3 && tree.State.TotalCollected==10 && catalog.GetCurrentCount(acquired,player)==10,
                    "write failure rolls back actual inventory grant, mature fruit consumption and task progress");
                Check(tree.Collect("tasks:fruit-retry").IsApplied && tree.State.TotalCollected==13
                    && profile.Save.Player.CharacterProperties.Treasures.Single(row=>row.ClassId==acquired).HitCount==13,"same receipt can retry after failed save");
                Check(profile.ApplyInventoryTransaction("tasks:world-reward",save=>OfflineInventoryOperations.GrantFromSource(save.Player,115,5,now,SourceOperate.WorldStageAward)).IsApplied
                    && catalog.GetCurrentCount(acquired,player)==18,"explicit original world-stage reward source joins fruit history");
                Check(profile.ApplyInventoryTransaction("tasks:other-source",save=>OfflineInventoryOperations.GrantFromSource(save.Player,115,5,now,SourceOperate.GmGive)).IsApplied
                    && catalog.GetCurrentCount(acquired,player)==18,"source-filtered task excludes other actual grants");
                Check(profile.ApplyInventoryTransaction("tasks:skill-history",save=>OfflineCumulativeCounters.Add(save.Player,new BlackboardDataKey(BlackboardDataType.SkillRankUpTimes),21)).IsApplied,
                    "other producers can use the shared original key store");
                Check(profile.ApplyInventoryTransaction("tasks:skill-acquire",save=>OfflineInventoryOperations.Grant(save.Player,skill,1,now)).IsApplied
                    && profile.Save.Player.CharacterProperties.Treasures.Single(row=>row.ClassId==skill).HitCount==21,"generic task acquisition includes pre-ownership history");
                checkpoint=File.ReadAllBytes(file);
                var restored=OfflineMainlineProgressSession.OpenCharacter(slots,slot);var restoredPlayer=new OfflineTreasureTaskPlayer(()=>restored.Save.Player);
                Check(catalog.GetCurrentCount(acquired,restoredPlayer)==18 && catalog.GetCurrentCount(cost,restoredPlayer)==7
                    && catalog.GetCurrentCount(skill,restoredPlayer)==21 && restored.Save.Player.CharacterProperties.Treasures.Single(row=>row.ClassId==acquired).HitCount==18
                    && File.ReadAllBytes(file).SequenceEqual(checkpoint),"cold restore preserves producer history, original query and owned progress without extra saves");
                var legacy=new OfflineCharacterPropertyProgress { CumulativeCounters=null };OfflineCharacterPropertyProgress.Normalize(legacy);
                Check(legacy.CumulativeCounters.Count==0 && OfflineCharacterPropertyProgress.IsValid(legacy),"missing legacy counter field normalizes without invented progress");
                var overflow=JsonUtility.FromJson<OfflinePlayerProgress>(JsonUtility.ToJson(restored.Save.Player));
                overflow.Inventory.RemoveAll(row=>row.ItemId==57);
                overflow.Inventory.Add(new OfflineItemStack { ItemId=57,Count=2 });
                OfflineCumulativeCounters.Set(overflow,new BlackboardDataKeyCostItem(57,null),long.MaxValue);
                string unchanged=JsonUtility.ToJson(overflow);
                Check(OfflineInventoryOperations.Consume(overflow,57,1,now).Status==InventoryOperationStatus.InvalidArgument
                    && JsonUtility.ToJson(overflow)==unchanged,"counter overflow rejects a direct debit before any mutation");
                OfflineCumulativeCounters.Set(overflow,new BlackboardDataKeyGetItem(57,null),long.MaxValue);
                unchanged=JsonUtility.ToJson(overflow);
                Check(OfflineInventoryOperations.Grant(overflow,57,1,now).Status==InventoryOperationStatus.InvalidArgument
                    && JsonUtility.ToJson(overflow)==unchanged,"counter overflow rejects a direct grant before any mutation");
                var list=restored.Save.Player.CharacterProperties.CumulativeCounters;
                var original=list.First();list.Add(new OfflineCumulativeCounter { DataType=original.DataType,ParamsKey=original.ParamsKey,Value=original.Value });
                Check(!OfflineCumulativeCounters.IsValid(list),"duplicate original key identities are invalid save data");
                list.RemoveAt(list.Count-1);original.Value=-1;
                Check(!OfflineCumulativeCounters.IsValid(list),"negative cumulative progress is invalid save data");
                Debug.Log("TREASURE_TASKS_RUNTIME_PASSED: "+checks);
                File.WriteAllText(Path.Combine(work,"task-counter-result.json"),JsonConvert.SerializeObject(new { success=true,checks }));
                EditorApplication.Exit(0);
            }catch(Exception error){Debug.LogException(error);EditorApplication.Exit(1);}
        }
    }
}
