using System;
using System.IO;
using System.Reflection;
using UnityEditor;
using UnityEngine;
using Zjcs.Presentation.Home;
using Zjcs.Official.BattleBgm;
using Zjcs.Official.WorldWindowBgm;

public static class CurrentDungeonResultWindowAssetsValidation
{
    [Serializable] sealed class Fixture { public Row[] prefabs; }
    [Serializable] sealed class Row { public string name; public int transforms; }
    public static void Check()
    {
        var fixture=JsonUtility.FromJson<Fixture>(File.ReadAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"dungeon-result-window-fixture.json")));
        foreach(var row in fixture.prefabs)
        {
            var root=Resources.Load<GameObject>("Dungeons/UI/"+row.name);
            if(!root||root.GetComponentsInChildren<Transform>(true).Length!=row.transforms)throw new InvalidOperationException("Current result-window hierarchy differs");
            foreach(var node in root.GetComponentsInChildren<Transform>(true))
                if(GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(node.gameObject)!=0)throw new InvalidOperationException("Unported original result-window component: "+node.name);
            var view=root.GetComponent<DailyDungeonResultPanelAdapter>();
            if(!view||!view.GameEndPanelBase||!view.CostMoneyContent||!view.PlayerSlot||!view.PlayerPrefab||!view.LeaveEndUIBtn)throw new InvalidOperationException("Native result-window fields missing");
            if(view.PlayerPrefab!=Resources.Load<GameObject>("Dungeons/UI/DailyDungeonEndPanelItem"))throw new InvalidOperationException("Native player row must use the installed current generic prefab");
            foreach(string field in new[]{"mQuilityPlayable","mDefaultQuilityPlayable","mDifficultyText","mGradeImage","mAwardContent"})
                if(typeof(DailyDungeonResultPanelAdapter).GetField(field,BindingFlags.Instance|BindingFlags.NonPublic).GetValue(view)==null)throw new InvalidOperationException("Native result-window field missing: "+field);
            var music=root.GetComponentInChildren<PopupWindowBgmController>(true);
            if(!music)throw new InvalidOperationException("Original window BGM controller missing");
            var config=(BgmEventConfig)typeof(PopupWindowBgmController).GetField("mBgmConfig",BindingFlags.Instance|BindingFlags.NonPublic).GetValue(music);
            if(config.PlayEvent.Id!=414602257||config.StopEvent.Id!=1666017479||config.ResumeEvent.Id!=414602257||config.PauseEvent.Id!=1666017479)
                throw new InvalidOperationException("Original typed window BGM events differ");
        }
    }
}
