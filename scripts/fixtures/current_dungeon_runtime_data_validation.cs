using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.World;

public static class CurrentDungeonRuntimeDataValidation
{
    [Serializable] sealed class Achievements { public DailyDungeonAchievementDefinition[] Rows; }
    static void Require(bool value,string reason) { if(!value)throw new InvalidOperationException("Current dungeon runtime: "+reason); }
    public static void Check()
    {
        var data=DailyDungeonModule.LoadCatalog();
        Require(!string.IsNullOrEmpty(data.manifest)&&data.dungeons.Length==90&&data.maps.Length==163&&data.rooms.Length==2173,"selected source and complete membership");
        var rooms=data.rooms.ToDictionary(row=>row.id);var stages=data.stages.ToDictionary(row=>row.id);
        var scenes=data.battleScenes.ToDictionary(row=>row.gameId);var formations=data.formations.ToDictionary(row=>row.id);
        var maps=data.maps.ToDictionary(row=>row.id);int levels=0,waves=0;
        foreach(var dungeon in data.dungeons)
        foreach(var level in dungeon.difficulties)
        {
            var map=maps[level.mapGroupId];Require(map.roomArray.Length==map.rowCount*map.columnCount,"native map dimensions");
            Require(rooms.ContainsKey(map.startRoomId),"native start room");
            foreach(int id in map.roomArray.Where(id=>id>0))Require(rooms.ContainsKey(id),"native map room membership");
            levels++;
        }
        foreach(var room in data.rooms)
        {
            Require(room.nextRoomIds.All(rooms.ContainsKey),"native next-room edges");
            if(room.stageId>0)Require(stages.ContainsKey(room.stageId),"native battle stage reference");
        }
        foreach(var stage in data.stages)
        {
            var scene=scenes[stage.gameId];Require(scene.gridWidth>0&&scene.gridHeight>0&&scene.gridOrigin.Length==3,"native scene geometry");
            Require(stage.waveMonsterOffsets.Length>0&&stage.waveMonsterOffsets.Last()==stage.waveMonsterIdsFlat.Length,"Unity serialized monster wave offsets");
            foreach(int id in stage.waveArrayIds.Where(id=>id>0)){Require(formations.ContainsKey(id),"native monster formation");waves++;}
        }
        Debug.Log("Current dungeon runtime data passed: "+levels+" difficulty bindings, "+stages.Count+" stages, "+scenes.Count+" scene geometries and "+waves+" wave formations.");
        CheckAchievements();
    }
    static void CheckAchievements()
    {
        var document=JsonUtility.FromJson<Achievements>(Resources.Load<TextAsset>("Dungeons/daily-dungeon-achievements").text);
        var actual=DailyDungeonAchievementRules.LoadDefault();var rows=document.Rows.OrderBy(row=>row.Id).ToArray();
        int index=0,position=0;long previous=0;
        while(position<rows.Length)
        {
            var row=rows[position];
            if(row.CycleIncrement==0)
            {
                var found=actual.Find(index);Require(found!=null&&found.SourceId==row.Id&&found.RequiredCount==row.RequiredCount,"original single achievement index/count");
                previous=row.RequiredCount;index++;position++;continue;
            }
            Require(row.CycleCount>0,"original cycle opener");int cycleCount=row.CycleCount,start=position;position++;
            while(position<rows.Length&&rows[position].CycleIncrement>0&&rows[position].CycleCount==0)position++;
            var cycle=rows.Skip(start).Take(position-start).ToArray();var values=new[]{previous}.Concat(cycle.Select(item=>(long)item.CycleIncrement)).ToArray();
            int length=cycleCount*cycle.Length;
            for(int local=0;local<length;local++)
            {
                long expected=previous+CurrentDungeonAchievementOriginalFormula.GetGenerateCycleValue(local+1,values);
                var found=actual.Find(index+local);var selected=cycle[local%cycle.Length];
                Require(found!=null&&found.Index==index+local&&found.SourceId==selected.Id&&found.RequiredCount==expected,"official source cycle arithmetic and saved reward index "+(index+local));
                Require(found.Rewards.Select(reward=>reward.ItemId+":"+reward.Count).SequenceEqual(selected.Rewards.Select(reward=>reward.ItemId+":"+reward.Count)),"native cyclic reward binding");
            }
            previous+=CurrentDungeonAchievementOriginalFormula.GetGenerateCycleValue(length,values);index+=length;
        }
        Require(actual.Find(index)==null&&index==4004,"original achievement segment boundaries");
        Debug.Log("Current dungeon achievement source comparison passed: "+index+" original reward indexes, counts and item bindings.");
    }
}
