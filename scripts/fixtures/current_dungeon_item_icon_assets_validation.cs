using System;
using System.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Official.WorldUI;
using Zjcs.Official.ProfessionUI;

public static class CurrentDungeonItemIconAssetsValidation
{
    public static void Check()
    {
        var root=AssetDatabase.LoadAssetAtPath<GameObject>("Assets/Game/Resources/Dungeons/UI/ItemIcon.prefab");
        if(!root||root.GetComponentsInChildren<Transform>(true).Length!=19)throw new InvalidOperationException("Current item-icon hierarchy differs");
        foreach(var node in root.GetComponentsInChildren<Transform>(true))
            if(GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(node.gameObject)!=0)throw new InvalidOperationException("Unported current item-icon component");
        var progress=root.GetComponentInChildren<WorldItemProgress>(true);
        if(!progress||!progress.mLeftCountText||!progress.mRightCountText||progress.mStateSwitcher==null||!root.GetComponentInChildren<ItemIconAttachment>(true))
            throw new InvalidOperationException("Current original progress or attachment fields are unbound");
        var serialized=new SerializedObject(progress);
        var configs=serialized.FindProperty("mStateSwitcher.mStateConfigs");
        if(configs.arraySize!=1||!(configs.GetArrayElementAtIndex(0).managedReferenceValue is WorldStateGameObjectConfig))
            throw new InvalidOperationException("Current original managed state type differs");
        var states=configs.GetArrayElementAtIndex(0).FindPropertyRelative("mStateGameObjectData.GoConfig");
        if(states.arraySize!=3)throw new InvalidOperationException("Current native state membership differs");
        for(int i=0;i<3;i++)
        {
            var state=states.GetArrayElementAtIndex(i);var objects=state.FindPropertyRelative("GameObjects");
            if(state.FindPropertyRelative("State.mValue").intValue!=i||objects.arraySize!=(i==2?1:3))throw new InvalidOperationException("Current native progress state differs");
            for(int j=0;j<objects.arraySize;j++)if(!objects.GetArrayElementAtIndex(j).objectReferenceValue)throw new InvalidOperationException("Current progress object reference is missing");
        }
    }
}
