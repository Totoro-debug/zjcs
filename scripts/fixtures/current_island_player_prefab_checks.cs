using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEngine;
using Zjcs.Official.EntityViews;
using Zjcs.Official.MapCharacterWaiting;
using Object=UnityEngine.Object;

// Checks Unity's actual imported native object/managed-reference graph. Runtime
// activation, service ownership and formal player playthrough are separate checks.
public static class CurrentIslandPlayerPrefabChecks
{
    const string Path="Assets/Official/CurrentIslandPlayer/Resources/IslandPlayer/Prefabs/EcEntity/MapWorld/WorldMapCharacter/3001.prefab";
    static void Need(bool value,string reason){if(!value)throw new InvalidDataException("Current original player prefab: "+reason);}
    static object Get(object owner,string field)
    {for(var t=owner.GetType();t!=null;t=t.BaseType){var f=t.GetField(field,BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.DeclaredOnly);if(f!=null)return f.GetValue(owner);}throw new MissingFieldException(field);}
    static void Walk(object value,HashSet<object> seen,List<object> views)
    {
        if(value==null||value is string||value is Object||value.GetType().IsPrimitive||value.GetType().IsEnum||!seen.Add(value))return;
        views.Add(value);
        if(value is IEnumerable many){foreach(var item in many)Walk(item,seen,views);return;}
        for(var t=value.GetType();t!=null&&t!=typeof(object);t=t.BaseType)
            foreach(var field in t.GetFields(BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.DeclaredOnly))
                if(field.IsPublic||field.GetCustomAttribute<SerializeField>()!=null||field.GetCustomAttribute<SerializeReference>()!=null)Walk(field.GetValue(value),seen,views);
    }
    static void Check(GameObject prefab)
    {
        Need(prefab,"native root object");
        var transforms=prefab.GetComponentsInChildren<Transform>(true);
        Need(transforms.All(t=>t.GetComponents<Component>().All(c=>c)),"every original Mono script resolves");
        var drivers=prefab.GetComponentsInChildren<ECViewDriver>(true);Need(drivers.Length>0,"native managed view driver");var views=new List<object>();
        foreach(var driver in drivers)
        {
            Need(!SerializationUtility.HasManagedReferencesWithMissingTypes(driver),"no missing managed reference types on native driver");
            var direct=(IList)Get(driver,"mECViews");Need(direct!=null&&direct.Count>0&&direct.Cast<object>().All(v=>v!=null),"all direct managed views deserialize");
            Walk(direct,new HashSet<object>(),views);
        }
        string[] required={"ECWorldMapCharacterView","ECMapControllerEntityRadarView","ECMapCharacterActionProviderView","ECMapCharacterActionWaitingIconView","ECMapCharacterExtendSupporterView","ECHonorTitlePlayableProviderView","ECCharacterAppearPlayableHandler","ECCharacterHonorTitlePlayableHandler"};
        foreach(var name in required)Need(views.Any(v=>v.GetType().Name==name),"original nested view survives serialization: "+name);
        var waiting=views.OfType<ECMapCharacterActionWaitingIconView>().Single();var slot=(Transform)Get(waiting,"mSlot");Need(slot&&slot.IsChildOf(prefab.transform),"waiting slot retains original in-prefab Transform reference");
        Need((string)Get(Get(waiting,"mWaitingIconPrefabGuidProxy"),"mAssetGuid")=="647a61b3bb9b51f4ca57e792b8365bf2","original waiting prefab GUID");
        foreach(var renderer in prefab.GetComponentsInChildren<Renderer>(true))
            foreach(var material in renderer.sharedMaterials)if(material)Need(material.shader&&material.shader.isSupported&&material.shader.name!="Hidden/InternalErrorShader","supported original renderer material: "+renderer.name);
        Debug.Log("CURRENT_ISLAND_PLAYER_PREFAB_GRAPH drivers="+drivers.Length+" managedViews="+views.OfType<IECView>().Count()+" transforms="+transforms.Length);
    }
    public static void Run()
    {
        try
        {
            var prefab=AssetDatabase.LoadAssetAtPath<GameObject>(Path);Need(prefab&&prefab.name=="3001","original root name");Check(prefab);
            // A real Unity prefab save/reimport catches [SerializeReference] data
            // that only looks valid in the generated YAML before import.
            var staging=new GameObject("Inactive native player serialization validation");staging.SetActive(false);var clone=Object.Instantiate(prefab,staging.transform,false);Check(clone);
            const string roundtrip="Assets/Official/CurrentIslandPlayer/RoundTrip3001.prefab";var saved=PrefabUtility.SaveAsPrefabAsset(clone,roundtrip);Need(saved,"Unity saved complete player graph");Object.DestroyImmediate(staging);AssetDatabase.ImportAsset(roundtrip,ImportAssetOptions.ForceUpdate);Check(AssetDatabase.LoadAssetAtPath<GameObject>(roundtrip));
            Debug.Log("CURRENT_ISLAND_PLAYER_PREFAB_SERIALIZATION_PASSED");EditorApplication.Exit(0);
        }
        catch(Exception error){Debug.LogException(error);EditorApplication.Exit(1);}
    }
}
