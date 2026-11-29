using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.WorldUI;
using Zjcs.Offline.ProfessionUI;

public static class CurrentDungeonRoomAssetsValidation
{
    [Serializable] sealed class Fixture { public Dependency[] dependencies; public int transforms,raw_images; }
    [Serializable] sealed class Dependency { public string path,kind,guid; }
    static void Require(bool value,string message) { if(!value)throw new InvalidOperationException("Current native room: "+message); }
    public static void Check()
    {
        var fixture=JsonUtility.FromJson<Fixture>(File.ReadAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"dungeon-room-assets-fixture.json")));
        foreach(var row in fixture.dependencies)
        {
            var asset=AssetDatabase.LoadMainAssetAtPath(row.path);
            Require(asset&&AssetDatabase.AssetPathToGUID(row.path)==row.guid,"current native dependency "+row.path);
            if(asset is AnimationClip clip)Require(clip.legacy,"original Legacy room animation "+row.path);
            if(asset is Material material)Require(material.shader,"current native material shader "+row.path);
            if(asset is Shader shader)Require(!ShaderUtil.GetShaderMessages(shader).Any(message=>message.severity==UnityEditor.Rendering.ShaderCompilerMessageSeverity.Error),"current native shader compile "+row.path);
        }
        var prefab=Resources.Load<GameObject>("Dungeons/UI/DailyDungeonBigMapRoomItem");
        Require(prefab,"current generic room prefab");
        var nodes=prefab.GetComponentsInChildren<Transform>(true);
        Require(nodes.Length==fixture.transforms,"complete original transform hierarchy");
        foreach(var node in nodes)Require(GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(node.gameObject)==0,"actual ported native scripts on "+node.name);
        var room=prefab.GetComponent<WorldDailyDungeonRoomItem>();
        Require(room&&room.ShowContentObj&&room.SelectContentObj&&room.ClickBtn&&room.Animation&&room.VoteAnimation,"both original room components have typed native bindings");
        Require(room.RoomRoadDatas.Length==3&&room.RoomRoadDatas.Select(road=>road.OffsetType).SequenceEqual(new[]{4,5,6}),"original road directions serialized");
        foreach(var road in room.RoomRoadDatas)Require(road.Object&&road.Image&&road.Animation&&road.Animation.GetClipCount()>0,"native incoming road references and animation");
        var rawImages=prefab.GetComponentsInChildren<RawImage>(true);
        Require(rawImages.Length==fixture.raw_images,"complete original portrait RawImage membership");
        foreach(var image in rawImages)Require(image.uvRect==new Rect(0,0,1,1),"original portrait UV rectangle deserialized");
        var graphics=prefab.GetComponentsInChildren<ProfessionNativeUiGraphic>(true);
        Require(graphics.Length==4&&graphics.Count(g=>g.canvasRenderers.Count==14)==2,"original avatar graphics and submesh renderer references");
        foreach(var graphic in graphics)Require(!graphic.skeletonDataAsset,"original uninitialized avatar prototypes retain null skeleton assets");
        var sounds=prefab.GetComponentsInChildren<Zjcs.Official.ProfessionUI.UIClickSound>(true);
        Require(sounds.Length==4&&sounds.All(s=>s.AkEvent!=null&&s.AkEvent.IsValid&&s.AkEvent.Id!=0),"original typed Wwise event references");
        Debug.Log("Current native room import passed: complete hierarchy, typed road/animation bindings, portrait UVs, avatar submesh references and original event metadata.");
    }
}
