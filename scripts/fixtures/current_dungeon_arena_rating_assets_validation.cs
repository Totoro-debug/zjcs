using System;
using System.IO;
using System.Reflection;
using UnityEditor;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;

public static class CurrentDungeonArenaRatingAssetsValidation
{
    public static void Check()
    {
        var fixture=JsonUtility.FromJson<Fixture>(File.ReadAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"dungeon-arena-rating-fixture.json")));
        foreach(var row in fixture.prefabs)
        {
            var root=AssetDatabase.LoadAssetAtPath<GameObject>("Assets/Game/Resources/Dungeons/UI/"+row.name+".prefab");
            if(!root||root.GetComponentsInChildren<Transform>(true).Length!=row.transforms)throw new InvalidOperationException("Current native rating hierarchy missing");
            foreach(var node in root.GetComponentsInChildren<Transform>(true))
                if(GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(node.gameObject)!=0)throw new InvalidOperationException("Unported native rating component: "+node.name);
            var view=root.GetComponent<ArenaOpponentCombatRatingInfo>();
            if(!view||!(typeof(ArenaOpponentCombatRatingInfo).GetField("mCombatRatingText",BindingFlags.Instance|BindingFlags.NonPublic).GetValue(view) is WorldMultiLanguageText))
                throw new InvalidOperationException("Native combat rating text binding missing");
        }
    }
    [Serializable] sealed class Fixture{public Row[] prefabs;}
    [Serializable] sealed class Row{public string name;public int transforms;}
}
