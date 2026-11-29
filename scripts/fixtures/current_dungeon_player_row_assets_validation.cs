using System;
using System.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Presentation.Home;
using Zjcs.Official.WorldUI;

public static class CurrentDungeonPlayerRowAssetsValidation
{
    public static void Check()
    {
        var root=AssetDatabase.LoadAssetAtPath<GameObject>("Assets/Game/Resources/Dungeons/UI/DailyDungeonEndPanelItem.prefab");
        if(!root||root.GetComponentsInChildren<Transform>(true).Length!=57)throw new InvalidOperationException("Current result player hierarchy differs");
        foreach(var node in root.GetComponentsInChildren<Transform>(true))
            if(GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(node.gameObject)!=0)throw new InvalidOperationException("Unported current result player component");
        var view=root.GetComponent<DailyDungeonResultPlayerRowAdapter>();
        if(!view||!view.ChestUI||!view.ChestUI.SkeletonGraphic||!view.ChestUI.AnimSequence||!view.ChestUI.Actor||!view.PlayerIcon||!view.ShowContentObj||!view.NameText||!view.DyeMaterial||!view.DyeMaterial.shader.isSupported)
            throw new InvalidOperationException("Current native player/chest/portrait fields are unbound");
        var serialized=new SerializedObject(view);
        if(serialized.FindProperty("mLayoutGroup").objectReferenceValue||serialized.FindProperty("mAwardShowInterval").floatValue!=.2f||serialized.FindProperty("mAwardScrollMinCount").intValue!=3||serialized.FindProperty("mDefaultAwardSlotScale").floatValue!=1)
            throw new InvalidOperationException("Current original result row contract differs");
        foreach(string field in new[]{"mAwardSlotPrefab","mAwardSlotRoot","mAwardAutoScroll","mFightThumbsUpUI"})
            if(!serialized.FindProperty(field).objectReferenceValue)throw new InvalidOperationException("Unbound current native field "+field);
        if(AssetDatabase.GetAssetPath(serialized.FindProperty("mAwardSlotPrefab").objectReferenceValue)!="Assets/Game/Resources/Dungeons/UI/DailyDungeonEndPaneAwardlItem.prefab")
            throw new InvalidOperationException("Bind the current generic external award-slot component");
        foreach(string field in new[]{"PlayerNameStateSwitcher","mOutputAdditionStateSwitcher","mExtraAwardStateSwitcher"})
        {
            var configs=serialized.FindProperty(field+".mStateConfigs");
            if(configs.arraySize!=1||configs.GetArrayElementAtIndex(0).managedReferenceValue==null)throw new InvalidOperationException("Unbound current player state "+field);
            if(field=="PlayerNameStateSwitcher"&&!(configs.GetArrayElementAtIndex(0).managedReferenceValue is WorldStateUIColorConfig))throw new InvalidOperationException("Current original player-name color state type differs");
        }
    }
}
