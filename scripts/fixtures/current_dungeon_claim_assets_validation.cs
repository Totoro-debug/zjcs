using System;
using System.IO;
using System.Reflection;
using UnityEditor;
using UnityEngine;
using Zjcs.Official.DungeonSettlementUI;
using Zjcs.Official.WorldUI;

public static class CurrentDungeonClaimAssetsValidation
{
    [Serializable]sealed class Fixture{public Row[] prefabs;}
    [Serializable]sealed class Row{public string name;public int transforms;}
    public static void Check()
    {
        var fixture=JsonUtility.FromJson<Fixture>(File.ReadAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"dungeon-claim-fixture.json")));
        foreach(var row in fixture.prefabs)
        {
            var root=Resources.Load<GameObject>("Dungeons/UI/"+row.name);
            if(!root||root.GetComponentsInChildren<Transform>(true).Length!=row.transforms)throw new InvalidOperationException("Original claim hierarchy changed");
            foreach(var node in root.GetComponentsInChildren<Transform>(true))
                if(GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(node.gameObject)!=0)throw new InvalidOperationException("Unported original claim component: "+node.name);
            var control=root.GetComponent<DailyDungeonCostMoneyContent>();
            if(!control||!control.ClickBtn||control.FreeStateSwitcher==null)throw new InvalidOperationException("Original typed claim fields missing");
            foreach(string field in new[]{"mAddCountBtn","mRemainCountTipText","mAwardTimesSwitcher"})
                if(typeof(DailyDungeonCostMoneyContent).GetField(field,BindingFlags.Instance|BindingFlags.NonPublic).GetValue(control)==null)throw new InvalidOperationException("Original claim field missing: "+field);
            if((int)DailyDungeonDifficulty.PrivateMap!=50)throw new InvalidOperationException("Original private-map difficulty changed");
        }
    }
}
