using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.Cooking;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.Cooking;
using R = CookingQueryReference;

[InitializeOnLoad]
public static class CookingQueryRulesValidation
{
    const string Active="Zjcs.CookingQueryRules.Active";
    static string Work=>Environment.GetEnvironmentVariable("ZJCS_COOKING_QUERY_OUTPUT");
    static int checks,errors;
    static CookingQueryRulesValidation(){EditorApplication.playModeStateChanged+=state=>{
        if(state==PlayModeStateChange.EnteredPlayMode&&SessionState.GetBool(Active,false))new GameObject("CookingQueryRulesRunner").AddComponent<Runner>();};}
    public static void Run()
    {
        string project=Environment.GetEnvironmentVariable("ZJCS_COOKING_QUERY_PROJECT");
        if(string.IsNullOrEmpty(Work)||string.IsNullOrEmpty(project)||Path.GetFullPath(Application.dataPath)!=Path.Combine(Path.GetFullPath(project),"Assets"))throw new InvalidOperationException("Use the owned isolated source project.");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);SessionState.SetBool(Active,true);EditorApplication.EnterPlaymode();
    }
    sealed class Runner:MonoBehaviour
    {
        IEnumerator Start(){Application.logMessageReceived+=Log;var steps=Exercise();while(true){object next;try{if(!steps.MoveNext())break;next=steps.Current;}catch(Exception ex){Finish(ex);yield break;}yield return next;}Finish(null);}
    }
    static void Log(string text,string stack,LogType type){if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert||text.Contains("was not found in the ["))errors++;}
    static void Require(bool condition,string message){checks++;if(!condition)throw new InvalidOperationException(message);}
    static R.CookingInfo Reference(OfficialCookingRecipe row)
    {
        R.ICondition condition;
        switch(row.conditionType){
            case "NoneCondition":condition=new R.NoneCondition();break;
            case "AlwaysCondition":condition=new R.AlwaysCondition();break;
            case "MapUnlockCondition":condition=new R.MapUnlockCondition{MapClassId=row.mapClassId};break;
            case "UsedItemCondition":condition=new R.UsedItemCondition{ClassId=row.formulaItemId,UseSourceOperate=(R.SourceOperate)row.useSourceOperate};break;
            default:throw new InvalidOperationException(row.conditionType);
        }
        var result=new R.CookingInfo{Id=row.id,Type=(R.CookingType)row.type,Condition=condition,Materials=row.materials?.ToDictionary(m=>m.itemId,m=>m.count)};
        foreach(var e in row.effects.Where(e=>e.type==0&&e.kind=="CookingExtraInfoRecovery"))result.EffectInfos.Add(R.CookingEffectType.Recovery,new R.CookingExtraInfoRecovery{CurePercent=e.curePercent,CureValue=e.cureValue});
        return result;
    }
    static R.CookingInfoParser Parser(IEnumerable<R.CookingInfo> rows){var p=new R.CookingInfoParser();foreach(var r in rows){p.configs.Add(r.Id,r);if(!p.CookingTypeDict.TryGetValue(r.Type,out var list))p.CookingTypeDict.Add(r.Type,list=new List<R.CookingInfo>());list.Add(r);}return p;}
    static void CheckQueries(OfficialCookingCatalog catalog)
    {
        var rows=catalog.Recipes.Select(Reference).ToArray();var parser=Parser(rows);R.Parsers.GameSettings.MaxCookingCountAtATime=catalog.Data.maxCookingCountAtATime;
        foreach(int mask in new[]{0,1,2,3})foreach(long amount in new[]{0L,517L,long.MaxValue}){
            var player=new R.Player();foreach(var item in catalog.Items)player.Items[item.id]=amount;
            if((mask&1)!=0)foreach(var r in catalog.Recipes.Where(r=>r.mapClassId>0))player.Maps.Add(r.mapClassId);
            if((mask&2)!=0)foreach(var r in catalog.Recipes.Where(r=>r.formulaItemId>0))player.ItemUsedManager.ItemUsedDataDict[r.formulaItemId]=new List<R.PlayerItemUsedDataWrap>{new R.PlayerItemUsedDataWrap{SourceOperate=(R.SourceOperate)r.useSourceOperate}};
            foreach(var row in catalog.Recipes){var r=parser.configs[row.id];bool met=OfficialCookingQueries.IsConditionMet(row.conditionType,row.mapClassId,row.formulaItemId,row.useSourceOperate,player.IsMapAccessible,
                (item,source)=>player.ItemUsedManager.ItemUsedDataDict.TryGetValue(item,out var records)&&records.Any(record=>source==0||(int)record.SourceOperate==source));
                Require(met==!r.IsLimit(player),"Original condition dispatch: "+row.id+"/"+mask);
                Require(OfficialCookingQueries.CalcCanMakeCount(r.Materials,catalog.Data.maxCookingCountAtATime,player.GetItemAmount)==r.CalcCanMakeCount(player),"Original material capacity and order: "+row.id);
            }
            var expected=new List<R.CookingInfo>();parser.GetUnlockedCooking(player,ref expected);var actual=new List<R.CookingInfo>{rows[0]};
            OfficialCookingQueries.GetUnlockedCooking(rows,r=>r.IsLimit(player),ref actual);
            Require(actual.SequenceEqual(expected),"Original unlocked scan clears output and retains table order.");
            Require(OfficialCookingQueries.GetLearnedCount(rows,r=>r.IsLimit(player))==parser.GetLearnedCount(player),"Original learned count includes exactly met conditions.");
            foreach(float hp in new[]{0f,1f,7.125f,1000f,float.MaxValue,float.NaN,float.PositiveInfinity,-1f}){
                player.MaxHp=hp;
                foreach(var r in rows.Where(r=>r.Type==R.CookingType.Recovery)){
                    var recovery=r.GetExtraInfo<R.CookingExtraInfoRecovery>(R.CookingEffectType.Recovery);
                    float got=OfficialCookingQueries.GetTotalCurePercent(recovery.CurePercent,recovery.CureValue,hp);
                    Require(got.Equals(recovery.GetTotalCurePercent(player)),"Original conditional float recovery: "+r.Id);
                    Require(OfficialCookingQueries.GetTotalCureValue(recovery.CurePercent,recovery.CureValue,hp)==recovery.GetTotalCureValue(hp),"Original recovery truncation: "+r.Id);
                    Require(OfficialCookingQueries.Float2Int(got)==R.Formula.Float2Int(got),"Display score keeps original conversion.");
                }
                Require(OfficialCookingQueries.GetBestUnlockedRecoveryCookingId(parser.CookingTypeDict[R.CookingType.Recovery],r=>r.IsLimit(player),r=>r.GetExtraInfo<R.CookingExtraInfoRecovery>(R.CookingEffectType.Recovery).GetTotalCurePercent(player),r=>r.Id,_=>throw new Exception("Missing current recovery type"))==parser.GetBestUnlockedRecoveryCookingId(player),"Raw float best-recovery selection and table-order ties.");
            }
        }
        var near=new[]{new R.CookingInfo{Id=1,Type=R.CookingType.Recovery,Condition=new R.NoneCondition()},new R.CookingInfo{Id=2,Type=R.CookingType.Recovery,Condition=new R.NoneCondition()}};
        near[0].EffectInfos.Add(R.CookingEffectType.Recovery,new R.CookingExtraInfoRecovery{CurePercent=.100009f});near[1].EffectInfos.Add(R.CookingEffectType.Recovery,new R.CookingExtraInfoRecovery{CurePercent=.100001f});
        var ties=Parser(near);var owner=new R.Player{MaxHp=1000};
        Require(ties.GetBestUnlockedRecoveryCookingId(owner)==1&&OfficialCookingQueries.GetBestUnlockedRecoveryCookingId(near,r=>r.IsLimit(owner),r=>r.GetExtraInfo<R.CookingExtraInfoRecovery>(R.CookingEffectType.Recovery).GetTotalCurePercent(owner),r=>r.Id,_=>{})==1,"Best recovery must retain differences below display-score precision.");
        Require(OfficialCookingQueries.CalcCanMakeCount(null,9999,_=>0)==0&&OfficialCookingQueries.CalcCanMakeCount(new Dictionary<int,long>(),9999,_=>0)==9999,"Original null and empty material dictionaries differ.");
        var messages=new List<string>();R.Log.Errors.Clear();ties.CookingTypeDict.Clear();int missing=ties.GetBestUnlockedRecoveryCookingId(owner);
        Require(OfficialCookingQueries.GetBestUnlockedRecoveryCookingId<R.CookingInfo>(null,_=>false,_=>0,_=>0,messages.Add)==missing&&messages.SequenceEqual(R.Log.Errors),"Missing recovery groups retain the original diagnostic and zero result.");
        foreach(var r in rows)Require(r.IsLimit(null),"Unavailable players keep all original recipes limited.");
    }
    static IEnumerator Exercise()
    {
        yield return null;
        var catalog=OfficialCookingCatalog.LoadDefault();CheckQueries(catalog);
        string saveRoot=Path.Combine(Work,"isolated-saves");var creation=CharacterCreationOfflineService.OpenDefault(saveRoot);string slot=creation.CreateSlot();var draft=creation.OpenDraft(slot);draft.name="料理规则";
        Require(creation.TryCreateCharacter(slot,draft,out string error)&&creation.TrySetInitialWeapon(slot,CharacterCreationOfflineService.SwordInitialWeaponType,out error),"Create actual isolated role: "+error);
        var profiles=new ProfileSlotCatalog(saveRoot);var profile=OfflineMainlineProgressSession.OpenCharacter(profiles,slot);var service=new OfflineCookingService(profile,catalog);
        int target=service.GetBestUnlockedRecoveryCookingId(()=>1000);Require(target>0,"The actual starting role has an original recovery recipe.");var recipe=service.GetRecipe(target);
        Require(profile.ApplyInventoryTransaction("cook-query:fund",next=>{next.Player.Inventory.RemoveAll(row=>row.ItemId==target||recipe.materials.Any(m=>m.itemId==row.ItemId));foreach(var m in recipe.materials)if(!OfflineInventoryOperations.Grant(next.Player,m.itemId,checked(m.count*4),DateTimeOffset.UtcNow.ToUnixTimeSeconds()).IsApplied)throw new InvalidOperationException("Funding failed");}).IsApplied,"Fund four actual recipe batches.");
        foreach(var disabled in catalog.Recipes.Where(row=>row.conditionType=="AlwaysCondition"))Require(!service.IsUnlocked(disabled)&&service.MaxBatch(disabled)==catalog.Data.maxCookingCountAtATime,"Original empty-dictionary disabled recipe stays locked: "+disabled.id);
        Require(!service.GetVisibleEntries(1000).Any(entry=>service.GetRecipe(entry.RecipeId).conditionType=="AlwaysCondition"),"Original permanently unmet recipes never enter the visible cooking list.");
        Require(service.Craft(target,2).IsApplied,"Actual local cooking consumes materials and grants two source outputs.");
        Require(OfflineMainlineProgressSession.OpenCharacter(profiles,slot).InventoryCount(target)==2L*recipe.count,"Cold disk reader confirms the cooking transaction.");
        var cold=OfflineMainlineProgressSession.OpenCharacter(profiles,slot);
        foreach(var material in recipe.materials)Require(cold.InventoryCount(material.itemId)==material.count*2,"Actual cooking preserves the two remaining batch costs.");
        var formula=catalog.Recipes.First(row=>row.conditionType=="UsedItemCondition");
        Require(profile.ApplyInventoryTransaction("cook-query:formula",next=>{if(!OfflineInventoryOperations.Grant(next.Player,formula.formulaItemId,1,DateTimeOffset.UtcNow.ToUnixTimeSeconds()).IsApplied)throw new InvalidOperationException("Formula funding failed");}).IsApplied,"Fund the actual formula.");
        Require(service.LearnFormula(formula.formulaItemId).IsApplied&&service.IsUnlocked(formula),"Actual formula learning and queries share the durable original use record.");
        cold=OfflineMainlineProgressSession.OpenCharacter(profiles,slot);Require(OfflineCookingUseHistory.HasUsed(cold.Save.Player,formula.formulaItemId,formula.useSourceOperate)&&OfflineCookingUseHistory.HasUsed(cold.Save.Player,formula.formulaItemId,0),"Specific-source and any-source use history survive cold reload.");
        cold.Save.Player.AppliedInventoryEventIds.Add("cooking:used-item:123");Require(!OfflineCookingUseHistory.HasUsed(cold.Save.Player,123,0),"Malformed unrelated event IDs never become recipe use records.");
        Require(errors==0,"Original query comparisons and actual transactions have no Unity errors.");
    }
    static void Finish(Exception exception)
    {
        SessionState.SetBool(Active,false);Application.logMessageReceived-=Log;
        if(exception==null){File.WriteAllText(Path.Combine(Work,"result.json"),"{\"success\":true,\"checks\":"+checks+"}");Debug.Log("COOKING_QUERY_RULES_PASSED: "+checks);}else Debug.LogException(exception);EditorApplication.Exit(exception==null?0:1);
    }
}
