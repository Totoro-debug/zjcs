using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Official.HomeEntityBindings;
using Zjcs.Official.HomeSkinConfiguration;
using Object=UnityEngine.Object;

public static class HomeSkinConfigurationValidation
{
    static int checks;
    static void Need(bool value,string message){if(!value)throw new Exception(message);checks++;}
    static void Set(object target,string name,object value)=>target.GetType().GetField(name,BindingFlags.Instance|BindingFlags.NonPublic).SetValue(target,value);
    static AssetGuidProxy<GameObject> Proxy(string value){var proxy=new AssetGuidProxy<GameObject>();Set(proxy,"mAssetGuid",value);return proxy;}
    static RandomRewardLeavePrefabConfig Group(int id,params KeyValuePair<int,List<AssetGuidProxy<GameObject>>>[] rows){var dict=new Zjcs.Official.ProfessionUI.MonoDictionary<int,List<AssetGuidProxy<GameObject>>>();foreach(var row in rows)dict.Add(row.Key,row.Value);return new RandomRewardLeavePrefabConfig{SkinId=id,WeatherPrefabsProxyDict=dict};}
    static KeyValuePair<int,List<AssetGuidProxy<GameObject>>> Row(int id,params string[] values){var list=new List<AssetGuidProxy<GameObject>>();foreach(string value in values)list.Add(Proxy(value));return new KeyValuePair<int,List<AssetGuidProxy<GameObject>>>(id,list);}

    public static void Run()
    {
        var expected=JObject.Parse(File.ReadAllText(Path.Combine(Application.dataPath,"Editor/HomeSkinConfigurationValidation/source.json")));
        var original=AssetDatabase.LoadAssetAtPath<HomeSkinConfig>(expected.Value<string>("asset").Substring(6));
        Need(original,"Original skin configuration asset imports as its actual runtime type");
        var serialized=JObject.Parse(EditorJsonUtility.ToJson(original));
        File.WriteAllText(Path.Combine(Application.dataPath,"Editor/HomeSkinConfigurationValidation/actual.json"),serialized.ToString());
        serialized=serialized["MonoBehaviour"] as JObject??serialized;
        foreach(var field in ((JObject)expected["configuration"]).Properties())
            Need(JToken.DeepEquals(field.Value,serialized[field.Name]),"Original complete serialized configuration field survives import: "+field.Name);
        int groups=0,weatherRows=0,leaves=0;
        foreach(var group in expected["configuration"]["mLeavePrefabConfigs"]){
            groups++;int skin=group.Value<int>("SkinId");
            var rows=group["WeatherPrefabsProxyDict"]["mSerializeBuffer"];
            foreach(var row in rows){
                weatherRows++;int weather=row.Value<int>("Key");int index=0;
                foreach(var proxy in row["Value"]){Need(original.GetLeavePrefab(skin,weather,index++).AssetGuid==proxy.Value<string>("mAssetGuid"),"Original ordered leaf GUID survives native import");leaves++;}
                Need(original.GetLeavePrefab(skin,weather,index)==null,"Original leaf list upper boundary returns null");
            }
            Need(original.GetLeavePrefab(skin,-123,0).AssetGuid==rows[0]["Value"][0].Value<string>("mAssetGuid"),"Unknown weather uses the matching group's first serialized weather entry");
        }
        var first=expected["configuration"]["mLeavePrefabConfigs"][0];
        Need(original.GetLeavePrefab(-123,-456,0).AssetGuid==first["WeatherPrefabsProxyDict"]["mSerializeBuffer"][0]["Value"][0].Value<string>("mAssetGuid"),"Unknown fruit-tree skin uses the first group and first weather");
        foreach(var row in expected["configuration"]["mWeatherMoonIndexDict"]["mSerializeBuffer"])
            Need(original.TryGetMoonIndex(row.Value<int>("Key"),out var value)&&value==row.Value<int>("Value"),"Original moon-index mapping survives native import");
        Need(!original.TryGetMoonIndex(-123,out _),"Unconfigured weather retains the original missing-moon result");
        int night=expected["configuration"].Value<int>("mEternalNightWeatherId");
        Need(original.EternalNightWeatherId==night&&original.IsEternalNightSkin(night)&&!original.IsEternalNightSkin(-123),"Original eternal-night identity is retained");
        Need(original.PhotoSize.x==expected["configuration"]["mPhotoSize"].Value<int>("x")&&original.PhotoSize.y==expected["configuration"]["mPhotoSize"].Value<int>("y"),"Original photo dimensions retain both integer axes");
        Need(original.EditSkinBehaviour==expected["configuration"].Value<string>("mEditSkinBehaviour"),"Original editing behavior identity is retained");

        var fixture=ScriptableObject.CreateInstance<HomeSkinConfig>();
        try{
            Set(fixture,"mLeavePrefabConfigs",new List<RandomRewardLeavePrefabConfig>{Group(40,Row(9,"a","b"),Row(2,"c")),Group(10,Row(8,"d"))});
            Need(fixture.GetLeavePrefab(40,9,1).AssetGuid=="b"&&fixture.GetLeavePrefab(40,2,0).AssetGuid=="c","Known skin and weather retain list index selection");
            Need(fixture.GetLeavePrefab(40,100,0).AssetGuid=="a","Weather fallback preserves authored insertion order instead of sorting numeric IDs");
            Need(fixture.GetLeavePrefab(100,8,0).AssetGuid=="a","Missing skin fallback preserves original group order");
            Need(fixture.GetLeavePrefab(10,999,0).AssetGuid=="d","Weather fallback stays in its matching skin group");
            Need(fixture.GetLeavePrefab(40,9,2)==null,"Original configured list boundary is inclusive of its length");
            bool rejected=false;try{fixture.GetLeavePrefab(40,9,-1);}catch(ArgumentOutOfRangeException){rejected=true;}
            Need(rejected,"Negative leaf indices retain the original list exception");
        }finally{Object.DestroyImmediate(fixture);}
        Debug.Log("HOME_SKIN_CONFIGURATION_PASSED: "+checks+" checks; "+groups+" original groups, "+weatherRows+" weather lists, "+leaves+" leaf references; complete payload and ordered fallbacks");
    }
}
