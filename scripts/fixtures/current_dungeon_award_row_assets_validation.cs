using System;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEngine;
using Zjcs.Official.BattleResultUI;

public static class CurrentDungeonAwardRowAssetsValidation
{
    public static void Check()
    {
        var root=AssetDatabase.LoadAssetAtPath<GameObject>("Assets/Game/Resources/Dungeons/UI/AwardPanelItem.prefab");
        if(!root||root.GetComponentsInChildren<Transform>(true).Length!=6)throw new InvalidOperationException("Current reward row hierarchy differs");
        foreach(var node in root.GetComponentsInChildren<Transform>(true))
            if(GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(node.gameObject)!=0)throw new InvalidOperationException("Unported current reward row component");
        var view=root.GetComponent<AwardPanelItem>();
        var anchor=(Transform)typeof(AwardPanelItem).GetField("mAnchor",BindingFlags.Instance|BindingFlags.NonPublic).GetValue(view);
        var animation=(Animation)typeof(AwardPanelItem).GetField("mShowAnimation",BindingFlags.Instance|BindingFlags.NonPublic).GetValue(view);
        if(!view||anchor!=root.transform.Find("DelayShow")||animation!=root.GetComponent<Animation>()||!animation.clip||!animation.clip.legacy)
            throw new InvalidOperationException("Current native reward-row fields are unbound");
        var bindings=AnimationUtility.GetCurveBindings(animation.clip);
        if(!bindings.Any(b=>b.path==""&&b.propertyName=="m_LocalScale.x")||!bindings.Any(b=>b.path==""&&b.propertyName=="m_Alpha"))
            throw new InvalidOperationException("Current original reward show animation must target its root");
    }
}
