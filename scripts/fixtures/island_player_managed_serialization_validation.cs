using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using UnityEditor;
using UnityEngine;
using Zjcs.Official.EntityViews;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.MapCharacterEffects;
using Zjcs.Official.PartnersUI;
using Zjcs.Official.WorldUI;
using Object=UnityEngine.Object;

public static class IslandPlayerManagedSerializationValidation
{
    static void Need(bool value,string reason){if(!value)throw new InvalidOperationException("Original player managed serialization: "+reason);}
    static FieldInfo Field(object owner,string name)
    {for(var type=owner.GetType();type!=null;type=type.BaseType){var field=type.GetField(name,BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.DeclaredOnly);if(field!=null)return field;}throw new MissingFieldException(name);}
    public static void Run()
    {
        int errors=0;Application.logMessageReceived+=(message,stack,type)=>{if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)errors++;};
        var root=new GameObject("Original player managed serialization fixture");root.SetActive(false);var child=new GameObject("Original slot reference");child.transform.SetParent(root.transform,false);
        var probe=root.AddComponent<IslandPlayerManagedSerializationProbe>();probe.Slot=child.transform;var world=new ECWorldMapCharacterView();var data=new MyMapCharacterDataSupporter();Field(data,"mMeSupportSlot").SetValue(data,child.transform);Field(data,"mTeamLeaderGo").SetValue(data,child);Field(world,"mData").SetValue(world,data);
        var shallow=new ECCharacterShallowEffectView();Field(shallow,"mAutoTransform").SetValue(shallow,true);probe.Views=new List<ECViewBase>{world,shallow};
        var animator=root.AddComponent<Animator>();var config=new StateAnimatorConfig();Field(config,"mStateAnimatorData").SetValue(config,new StateAnimatorData{Animator=animator,Parameters=new List<StateAnimatorData.ParameterKV>{new StateAnimatorData.ParameterKV{State=2,Parameter=new StateAnimatorData.ParameterData{ParameterName="alive_status",ParameterType=AnimatorControllerParameterType.Float,FloatValue=3.25f}}}});probe.State=config;
        Directory.CreateDirectory("Assets/Validation");const string path="Assets/Validation/PlayerManagedBindings.prefab";PrefabUtility.SaveAsPrefabAsset(root,path);Object.DestroyImmediate(root);AssetDatabase.ImportAsset(path,ImportAssetOptions.ForceSynchronousImport|ImportAssetOptions.ForceUpdate);
        var prefab=AssetDatabase.LoadAssetAtPath<GameObject>(path);var restored=prefab.GetComponent<IslandPlayerManagedSerializationProbe>();Need(restored&&restored.Views?.Count==2,"both managed views survive native prefab import");Need(restored.Views[0] is ECWorldMapCharacterView&&restored.Views[1] is ECCharacterShallowEffectView,"both original view types survive");
        var restoredData=(MyMapCharacterDataSupporter)Field(restored.Views[0],"mData").GetValue(restored.Views[0]);Need(restoredData!=null&&ReferenceEquals(Field(restoredData,"mMeSupportSlot").GetValue(restoredData),restored.Slot)&&ReferenceEquals(Field(restoredData,"mTeamLeaderGo").GetValue(restoredData),restored.Slot.gameObject),"inherited private authoring fields retain the actual prefab child references");Need((bool)Field(restored.Views[1],"mAutoTransform").GetValue(restored.Views[1]),"original shallow effect authoring flag survives");
        Need(restored.State is StateAnimatorConfig,"common state animator configuration implements the player's state interface");var restoredAnimator=(StateAnimatorData)Field(restored.State,"mStateAnimatorData").GetValue(restored.State);Need(restoredAnimator.Animator==prefab.GetComponent<Animator>()&&restoredAnimator.Parameters.Count==1&&(int)restoredAnimator.Parameters[0].State==2&&restoredAnimator.Parameters[0].Parameter.FloatValue==3.25f,"complete common animator data retains native object, state and parameter fields");Need(errors==0,"serialization reports no errors");Debug.Log("ISLAND_PLAYER_MANAGED_SERIALIZATION_PASSED");EditorApplication.Exit(0);
    }
}
