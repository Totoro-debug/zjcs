using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEngine;
using Zjcs.Official.WorldUI;
using P=Zjcs.Official.ProfessionUI;

public static class CurrentDungeonDifficultyTabsAssetsValidation
{
    public static void Check()
    {
        CurrentDungeonTipNodesValidation.Check();
        var fixture=JsonUtility.FromJson<Fixture>(File.ReadAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"dungeon-difficulty-tabs-fixture.json")));
        var types=new HashSet<Type>();
        foreach(var row in fixture.prefabs)
        {
            string path="Assets/Game/Resources/Dungeons/UI/"+row.name+".prefab";
            var root=AssetDatabase.LoadAssetAtPath<GameObject>(path);
            if(!root||root.GetComponentsInChildren<Transform>(true).Length!=row.transforms)throw new InvalidOperationException("Current difficulty-tab hierarchy missing");
            foreach(var node in root.GetComponentsInChildren<Transform>(true))
                if(GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(node.gameObject)!=0)throw new InvalidOperationException("Unported current difficulty-tab component: "+node.name);
            var tab=root.GetComponent<WorldTabItem>();var animation=root.GetComponentInChildren<WorldTabAnimatorTransition>(true);
            if(!tab||!animation||!animation.Anim||!animation.Anim.runtimeAnimatorController)throw new InvalidOperationException("Current native difficulty-tab animator missing");
            foreach(string dependency in AssetDatabase.GetDependencies(path,true))
            {
                var asset=AssetDatabase.LoadMainAssetAtPath(dependency);
                if(!(asset is ScriptableObject))continue;
                if(UnityEditor.SerializationUtility.HasManagedReferencesWithMissingTypes(asset))throw new InvalidOperationException("Unported native managed reference: "+dependency);
                var serialized=new SerializedObject(asset);var property=serialized.GetIterator();
                while(property.Next(true))
                    if(property.propertyType==SerializedPropertyType.ManagedReference&&property.managedReferenceValue is P.TipDotConditionNodeBase condition)types.Add(condition.GetType());
            }
        }
        if(!types.Contains(typeof(P.TipDotDailyDungeonAchievementConditionNode))||!types.Contains(typeof(P.TipDotDailyDungeonCanUnlockDifficultyConditionNode))||!types.Contains(typeof(P.TipDotDailyDungeonFreeCountCondtionNode)))
            throw new InvalidOperationException("Current native tab dependency closure lost an original dungeon condition node");
        Debug.Log("Current native difficulty tabs imported with full hierarchy, animator overrides and all original managed dungeon-condition types.");
    }
    [Serializable] sealed class Fixture{public Row[] prefabs;}
    [Serializable] sealed class Row{public string name;public int transforms;}
}
