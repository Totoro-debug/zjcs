using System;
using UnityEditor;
using UnityEngine;
using Zjcs.Official.HomeAwardUI;
using Zjcs.Official.WorldUI;

public static class CurrentDungeonItemAwardAssetsValidation
{
    public static void Check()
    {
        var root=AssetDatabase.LoadAssetAtPath<GameObject>("Assets/Game/Resources/Dungeons/UI/ItemAwardIcon.prefab");
        if(!root||root.GetComponentsInChildren<Transform>(true).Length!=16)throw new InvalidOperationException("Current award-container hierarchy differs");
        foreach(var node in root.GetComponentsInChildren<Transform>(true))
            if(GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(node.gameObject)!=0)throw new InvalidOperationException("Unported current award-container component");
        var view=root.GetComponent<HomeAwardIcon>();
        if(!view||view.Anchor!=root.transform.Find("Anchor")||!view.AgioIcon.IsVaild||!view.RecycleItemIcon.IsVaild||!view.AgioCountText||!view.RecycleText)
            throw new InvalidOperationException("Current native award-container fields are unbound");
        var configs=new SerializedObject(view).FindProperty("mIconStateSwitcher.mStateConfigs");
        if(configs.arraySize!=1||!(configs.GetArrayElementAtIndex(0).managedReferenceValue is WorldStateGameObjectConfig))throw new InvalidOperationException("Current original award managed state type differs");
        var states=configs.GetArrayElementAtIndex(0).FindPropertyRelative("mStateGameObjectData.GoConfig");
        if(states.arraySize!=3)throw new InvalidOperationException("Current original award states differ");
        for(int i=0;i<3;i++)
        {
            var state=states.GetArrayElementAtIndex(i);var objects=state.FindPropertyRelative("GameObjects");
            if(state.FindPropertyRelative("State.mValue").intValue!=i+1||objects.arraySize!=(i==2?5:3))throw new InvalidOperationException("Current native award state membership differs");
            for(int j=0;j<objects.arraySize;j++)if(!objects.GetArrayElementAtIndex(j).objectReferenceValue)throw new InvalidOperationException("Current award state object reference is missing");
        }
    }
}
