using System;
using UnityEditor;
using UnityEngine;
using Zjcs.Presentation.Home;

public static class CurrentDungeonRewardSlotAssetsValidation
{
    public static void Check()
    {
        var root=AssetDatabase.LoadAssetAtPath<GameObject>("Assets/Game/Resources/Dungeons/UI/DailyDungeonEndPaneAwardlItem.prefab");
        if(!root||root.GetComponentsInChildren<Transform>(true).Length!=4)throw new InvalidOperationException("Current native reward-slot hierarchy missing");
        foreach(var node in root.GetComponentsInChildren<Transform>(true))
            if(GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(node.gameObject)!=0)throw new InvalidOperationException("Unported reward-slot component: "+node.name);
        var view=root.GetComponent<DailyDungeonResultAwardSlotAdapter>();
        if(!view||view.AwardGo!=root.transform.Find("Content").gameObject||view.LoopEffectGo!=root.transform.Find("Content/QualityEffectGo").gameObject||view.IconSlot!=root.transform.Find("Content/ItemGo")||view.Animation!=root.GetComponent<Animation>())
            throw new InvalidOperationException("Current serialized award-slot fields are unbound");
        var clip=view.Animation.clip;var events=AnimationUtility.GetAnimationEvents(clip);
        if(!clip||!clip.legacy||events.Length!=1||events[0].functionName!="OpenAward"||Mathf.Abs(events[0].time-.1f)>.00001f)
            throw new InvalidOperationException("Current reward-slot opening event differs");
    }
}
