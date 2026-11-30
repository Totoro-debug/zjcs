using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Official.NpcAdventureUI;

public static class CurrentNpcSelectionAssetValidation
{
    [Serializable] sealed class Result { public bool passed; public string error; public int npcs, skills, images, textures; }
    static void Require(bool value,string reason)
    { if(!value)throw new InvalidOperationException("Current native selector resource: "+reason); }
    public static void Run()
    {
        string target=Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"current-npc-selection-assets-result.json");
        try
        {
            var data=NpcSelectionAssets.LoadDefault();
            Require(data.Npcs.Length==82 && data.Items.Length==400 && data.Images.Length==501 && data.ProfessionImages.Length==4,"exact selected current source membership");
            Require(data.MaximumPlayers==3 && data.ActiveSlots==4 && data.PassiveSlots==4 && data.DefaultSkillPlanOfInfoPanel==0 && data.SkillPlanMaxCount==8,"native invite and slot configuration");
            var textures=new HashSet<Texture2D>();
            var images=data.Images.ToDictionary(row=>row.Path,StringComparer.Ordinal);
            foreach(var row in data.Images)
            {
                Require(!string.IsNullOrEmpty(row.AssetGuid) && row.Sprite && row.Sprite.texture,"complete exact image binding "+row.Path);
                Require(row.Sprite.vertices.Length>0 && row.Sprite.triangles.Length>0 && row.Sprite.rect.width>0 && row.Sprite.rect.height>0,"native geometry "+row.Path);
                textures.Add(row.Sprite.texture);
            }
            foreach(var row in data.ProfessionImages)
            {
                Require(!string.IsNullOrEmpty(row.AssetGuid) && row.Sprite && row.Sprite.texture,"current profession icon");
                textures.Add(row.Sprite.texture);
            }
            foreach(var npc in data.Npcs)
            {
                Require(images.ContainsKey("Assets/Image/"+npc.FigureImage) && images.ContainsKey("Assets/Image/"+npc.SmallBgImage),"NPC figure and background "+npc.Id);
                Require(data.ProfessionImages.Any(row=>row.Profession==npc.TravelProfession),"NPC travel profession icon "+npc.Id);
                Require(data.Levels.Any(row=>row.ClassId==npc.Id),"NPC current level rules "+npc.Id);
            }
            var items=data.Items.ToDictionary(row=>row.ClassId);
            var professions=data.Professions.ToDictionary(row=>row.ClassId);
            var ranks=new HashSet<int>(data.Ranks.Select(row=>row.Rank));
            foreach(var level in data.Levels)Require(professions.ContainsKey(level.ProfessionDetailId),"level-to-loadout reference");
            foreach(var row in data.Professions)
            {
                Require(row.ActiveSkills.Length==row.ActiveSkillRanks.Length && row.PassiveSkills.Length==row.PassiveSkillRanks.Length,"matching native skill/rank arrays");
                Require(row.ActiveSkills.Length<=data.ActiveSlots && row.PassiveSkills.Length<=data.PassiveSlots,"loadout fits original slot counts");
                foreach(int id in row.ActiveSkills.Concat(row.PassiveSkills))Require(items.ContainsKey(id),"actual current loadout skill "+id);
            }
            foreach(var row in data.Items)
                Require(images.ContainsKey("Assets/Image/"+row.RawIcon) && ranks.Contains(row.Rank),"actual skill sprite and rank "+row.ClassId);
            foreach(var prefab in new[]{data.SkillIconPrefab,data.EmptyIconPrefab})
            {
                Require(prefab,"current native icon prefab");
                foreach(var node in prefab.GetComponentsInChildren<Transform>(true))
                    Require(GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(node.gameObject)==0,"every original icon controller imported");
                Require(prefab.GetComponent<Zjcs.Official.ProfessionUI.ItemIcon>(),"native item icon controller");
            }
            Require(data.SkillIconPrefab.GetComponent<Zjcs.Official.ProfessionUI.ItemIconSkill>(),"native skill icon controller");
            Require(data.EmptyIconPrefab.GetComponent<ItemIconEmpty>(),"native empty-slot icon controller");
            Require(data.ItemConfig && data.AttachmentConfig && data.HintPrefab && !string.IsNullOrEmpty(data.HintAssetGuid),"complete current item configuration and hint attachment");
            var projection=new Zjcs.Offline.NpcAdventureUI.OfflineNpcSelectionData(data);
            foreach(var npc in data.Npcs)
            {
                var groups=data.Levels.Where(row=>row.ClassId==npc.Id).GroupBy(row=>row.Rank).ToArray();
                foreach(var group in groups)
                {
                    var lowest=projection.CreateBrief(npc.Id,int.MinValue,group.Key);
                    var highest=projection.CreateBrief(npc.Id,int.MaxValue,group.Key);
                    Require(lowest.Level==group.Min(row=>row.MinLevel) && highest.Level==group.Max(row=>row.MaxLevel),"original level clamp at both ends "+npc.Id);
                    foreach(var level in group)
                    foreach(int value in new[]{level.MinLevel,level.MaxLevel})
                    {
                        var brief=projection.CreateBrief(npc.Id,value,group.Key);
                        var configured=professions[brief.ProfessionDetailId];
                        Require(brief.Profession==configured.Profession && brief.Level==value,"native profession and effective level "+npc.Id);
                        for(int slot=0;slot<data.ActiveSlots;slot++)
                        {
                            var skill=brief.GetActiveSkillItem(slot,data.DefaultSkillPlanOfInfoPanel) as Zjcs.Offline.NpcAdventureUI.OfflineNpcSelectionData.Skill;
                            if(slot>=configured.ActiveSkills.Length){Require(skill==null,"unconfigured active slot stays empty");continue;}
                            int id=configured.ActiveSkills[slot];int rank=Math.Max(configured.ActiveSkillRanks[slot],items[id].Rank);
                            Require(skill!=null && skill.Id==id && skill.Rank==rank && skill.Level==value+configured.SkillLevelOffset && (int)skill.GetQuality()==data.Ranks.Single(row=>row.Rank==rank).Quality,"native active item/rank/level/quality "+npc.Id);
                        }
                        for(int slot=0;slot<data.PassiveSlots;slot++)
                        {
                            var skill=brief.GetPassiveSkillItem(slot,data.DefaultSkillPlanOfInfoPanel) as Zjcs.Offline.NpcAdventureUI.OfflineNpcSelectionData.Skill;
                            if(slot>=configured.PassiveSkills.Length){Require(skill==null,"unconfigured passive slot stays empty");continue;}
                            int id=configured.PassiveSkills[slot];int rank=Math.Max(configured.PassiveSkillRanks[slot],items[id].Rank);
                            Require(skill!=null && skill.Id==id && skill.Rank==rank && skill.Level==value+configured.SkillLevelOffset,"native passive item/rank/level "+npc.Id);
                        }
                    }
                }
                var fallback=projection.CreateBrief(npc.Id,1,int.MaxValue);
                Require(fallback.Rank==groups.Max(group=>group.Key),"original missing-rank fallback "+npc.Id);
            }
            Require(textures.All(texture=>texture.width>0 && texture.height>0 && texture.mipmapCount>0),"complete imported texture payloads");
            var resources=new Zjcs.Offline.NpcAdventureUI.OfflineNpcSelectionResources(data);
            foreach(var row in data.Images)
            {
                var operation=resources.LoadAssetAsync<Sprite>(row.Path);int completed=0;
                operation.Completed+=loaded=>{Require(loaded.Status==2 && loaded.Result==row.Sprite,"exact locally completed image operation");completed++;};
                Require(completed==1 && resources.OutstandingOperations==1,"completed callback and lease ownership");
                operation.Dispose();operation.Dispose();Require(resources.OutstandingOperations==0,"idempotent resource release");
                bool rejected=false;try{var ignored=operation.Result;}catch(ObjectDisposedException){rejected=true;}
                Require(rejected,"released operation rejects access");
            }
            foreach(var row in data.Npcs)
            {
                using(var figure=resources.Sprite(row.FigureImage))Require(figure.Result==images["Assets/Image/"+row.FigureImage].Sprite,"native NPC sprite address lease");
            }
            foreach(var row in data.ProfessionImages)
                using(var profession=resources.SpriteByGuid(row.AssetGuid))Require(profession.Result==row.Sprite,"native profession GUID lease");
            using(var hint=resources.LoadAssetByGuid<GameObject>(data.HintAssetGuid))Require(hint.Status==2 && hint.Result==data.HintPrefab,"current hint attachment GUID binding");
            using(var absent=resources.LoadAsset<Sprite>("Missing native resource"))Require(absent.Status==3 && absent.Result==null,"unbound resource preserves failed operation state");
            Require(resources.OutstandingOperations==0,"all selector resources released");
            File.WriteAllText(target,JsonUtility.ToJson(new Result{passed=true,npcs=data.Npcs.Length,skills=data.Items.Length,images=data.Images.Length,textures=textures.Count},true));
            Debug.Log("CURRENT_NPC_SELECTION_ASSETS_PASSED complete current sprite geometry, textures, native icon controllers and typed loadout references. Rendered full-window behavior remains a separate check.");
            EditorApplication.Exit(0);
        }
        catch(Exception error)
        {
            File.WriteAllText(target,JsonUtility.ToJson(new Result{passed=false,error=error.ToString()},true));
            Debug.LogException(error);EditorApplication.Exit(1);
        }
    }
}
