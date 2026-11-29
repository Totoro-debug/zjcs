using System;
using System.IO;
using UnityEditor;
using UnityEngine;
using Zjcs.Official.WorldUI;

public static class CurrentDungeonControlsAssetsValidation
{
    public static void Check()
    {
        var fixture=JsonUtility.FromJson<Fixture>(File.ReadAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"dungeon-controls-fixture.json")));
        foreach(var row in fixture.prefabs)
        {
            var root=AssetDatabase.LoadAssetAtPath<GameObject>("Assets/Game/Resources/Dungeons/UI/"+row.name+".prefab");
            if(!root||root.GetComponentsInChildren<Transform>(true).Length!=row.transforms)throw new InvalidOperationException("Current native control hierarchy missing: "+row.name);
            foreach(var node in root.GetComponentsInChildren<Transform>(true))
                if(GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(node.gameObject)!=0)throw new InvalidOperationException("Unported current control component: "+node.name);
            if(row.name=="ArenaGroupInfoBtn")
            {
                var layout=root.GetComponentInChildren<WorldLayoutElementClamper>(true);
                if(!layout||layout.MaxPreferredWidth!=255||layout.MaxPreferredHeight!=50)throw new InvalidOperationException("Native layout bounds changed");
            }
            else
            {
                var tab=root.GetComponent<WorldTabItem>();var animation=root.GetComponentInChildren<WorldTabAnimatorTransition>(true);
                if(!tab||!animation||!animation.Anim||!animation.Anim.runtimeAnimatorController)
                    throw new InvalidOperationException("Native tab animation binding missing: tab="+tab+", transition="+animation+", animator="+(animation?animation.Anim:null)+", controller="+(animation&&animation.Anim?animation.Anim.runtimeAnimatorController:null));
            }
        }
        Debug.Log("Current native controls imported with complete hierarchy and typed layout/tab references.");
    }
    [Serializable] sealed class Fixture{public Row[] prefabs;}
    [Serializable] sealed class Row{public string name;public int transforms;}
}
