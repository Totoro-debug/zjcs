using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.ProfessionUI;

public static class CurrentDungeonWindowAssetsValidation
{
    [Serializable] sealed class Fixture { public int transforms; public Dependency[] dependencies; }
    [Serializable] sealed class Dependency { public string path,guid; }
    static void Require(bool value,string message) { if(!value)throw new InvalidOperationException("Current native window: "+message); }
    public static void Check()
    {
        var fixture=JsonUtility.FromJson<Fixture>(File.ReadAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"dungeon-window-assets-fixture.json")));
        foreach(var row in fixture.dependencies)
        {
            var asset=AssetDatabase.LoadMainAssetAtPath(row.path);
            Require(asset&&AssetDatabase.AssetPathToGUID(row.path)==row.guid,"current native dependency "+row.path);
            if(asset is Material material)Require(material.shader,"current material shader "+row.path);
            if(asset is Shader shader)Require(!ShaderUtil.GetShaderMessages(shader).Any(message=>message.severity==UnityEditor.Rendering.ShaderCompilerMessageSeverity.Error),"shader compile "+row.path);
        }
        var prefab=Resources.Load<GameObject>("Dungeons/UI/DailyDungeonBigMapDialog");
        Require(prefab,"generic native route prefab");
        Require(Resources.Load<GameObject>("Dungeons/UI/884_156692/DailyDungeonBigMapDialog")==null,"superseded window unavailable");
        var nodes=prefab.GetComponentsInChildren<Transform>(true);
        Require(nodes.Length==fixture.transforms,"complete current native hierarchy");
        foreach(var node in nodes)Require(GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(node.gameObject)==0,"ported scripts on "+node.name);
        Require(prefab.GetComponent<WorldPopupWindow>()&&prefab.GetComponent<WorldPopupWindow>().mShowClip&&prefab.GetComponent<WorldPopupWindow>().mHideClip,"original popup clips");
        var scrolls=prefab.GetComponentsInChildren<LoopVerticalScrollRect>(true);
        Require(scrolls.Length==2&&scrolls.All(scroll=>scroll.content&&scroll.viewport&&scroll.DefaultPrefabSource.Prefab),"current scroll and native room references");
        var health=prefab.GetComponentsInChildren<WorldGameCharacterHpUI>(true);
        Require(health.Length==4,"original team health components");
        foreach(var value in health)Require(new SerializedObject(value).FindProperty("mSlider").objectReferenceValue,"typed current health slider");
        Require(prefab.GetComponentsInChildren<WorldDailyDungeonBigMapDialogGradeGrid>(true).Length==2,"original grade grids");
        Debug.Log("Current native window import passed: complete hierarchy, typed scripts, popup clips, both room scrolls and team health references.");
    }
}
