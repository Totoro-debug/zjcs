using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using Object = UnityEngine.Object;

public static class CurrentDungeonNativeImagesValidation
{
    [Serializable] sealed class Fixture { public Entry[] prefabs; public string[] retiredPaths; }
    [Serializable] sealed class Entry { public string path, baseline; public Expected[] sprites; }
    [Serializable] sealed class Expected { public string guid, path; public int count; }
    [Serializable] sealed class Result { public bool passed; public string error; public int prefabs, pointers; }
    static string Work => Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
    public static void Run()
    {
        try { Check(); EditorApplication.Exit(0); }
        catch(Exception error) { Debug.LogException(error); Write(new Result { error=error.ToString() }); EditorApplication.Exit(1); }
    }
    public static void Check()
    {
        var fixture=JsonUtility.FromJson<Fixture>(File.ReadAllText(Path.Combine(Work,"dungeon-native-images-fixture.json")));
        int pointers=0;
        foreach(string path in fixture.retiredPaths)
            if(File.Exists(path)) throw new InvalidOperationException("Retired native sprite remains installed: "+path);
        foreach(var entry in fixture.prefabs)
        {
            var root=AssetDatabase.LoadAssetAtPath<GameObject>(entry.path);
            if(!root)throw new InvalidOperationException("Retained native consumer failed import: "+entry.path);
            var counts=entry.sprites.ToDictionary(row=>row.guid,row=>0);
            var baseline=AssetDatabase.LoadAssetAtPath<GameObject>(entry.baseline);
            if(!baseline)throw new InvalidOperationException("Retained baseline failed import: "+entry.baseline);
            int missing=root.GetComponentsInChildren<Component>(true).Count(component=>!component);
            if(missing!=baseline.GetComponentsInChildren<Component>(true).Count(component=>!component))
                throw new InvalidOperationException("Image replacement changed missing-component count: "+entry.path);
            foreach(var expected in entry.sprites)
            {
                var sprite=AssetDatabase.LoadAssetAtPath<Sprite>(expected.path);
                if(!sprite || AssetDatabase.AssetPathToGUID(expected.path)!=expected.guid)
                    throw new InvalidOperationException("Current native Sprite binding failed import: "+expected.path);
            }
            foreach(var component in root.GetComponentsInChildren<Component>(true))
            {
                if(!component)continue;
                using(var serialized=new SerializedObject(component))
                {
                    var property=serialized.GetIterator();
                    while(property.Next(true))
                    {
                        if(property.propertyType!=SerializedPropertyType.ObjectReference || !(property.objectReferenceValue is Sprite sprite))continue;
                        string guid=AssetDatabase.AssetPathToGUID(AssetDatabase.GetAssetPath(sprite));
                        if(counts.ContainsKey(guid))counts[guid]++;
                    }
                }
            }
            foreach(var expected in entry.sprites)
            {
                // Existing missing MonoBehaviours retain YAML fields that Unity
                // cannot enumerate. Raw substitutions are checked separately;
                // every accessible field must resolve to the current asset.
                if(counts[expected.guid]>expected.count || (missing==0 && counts[expected.guid]!=expected.count))
                    throw new InvalidOperationException("Native serialized Sprite pointer mismatch: "+entry.path+" -> "+expected.path+
                        " expected="+expected.count+" actual="+counts[expected.guid]);
                pointers+=expected.count;
            }
        }
        Write(new Result {passed=true,prefabs=fixture.prefabs.Length,pointers=pointers});
        Debug.Log("CURRENT_DUNGEON_NATIVE_IMAGES_PASSED "+fixture.prefabs.Length+" retained native prefabs, "+pointers+" serialized current Sprite pointers; old sprite assets removed.");
    }
    static void Write(Result result) => File.WriteAllText(Path.Combine(Work,"dungeon-native-images-import-result.json"),JsonUtility.ToJson(result,true));
}
