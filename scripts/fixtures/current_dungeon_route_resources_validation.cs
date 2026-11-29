using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;
using Spine.Unity;
using Object=UnityEngine.Object;

public static class CurrentDungeonRouteResourcesValidation
{
    [Serializable] sealed class Fixture { public Asset[] assets; public MaterialExpected[] materials; public Controller[] controllers; public HighTexture[] highTextures; }
    [Serializable] sealed class HighTexture { public string guid; public int width,height,mips; }
    [Serializable] sealed class Asset { public string path,type,guid; }
    [Serializable] sealed class Pointer { public string guid; public long fileID; }
    [Serializable] sealed class Scalar { public string name; public float value; }
    [Serializable] sealed class TextureExpected { public string name,guid; public Vector2 scale,offset; }
    [Serializable] sealed class MaterialExpected { public string path; public Pointer shader; public Scalar[] floats; public TextureExpected[] textures; }
    [Serializable] sealed class Controller { public string path,layer; }
    static void Require(bool value,string reason) { if(!value)throw new InvalidOperationException("Current route resource: "+reason); }
    public static void Run()
    {
        try { Check();EditorApplication.Exit(0); }
        catch(Exception error) { Debug.LogException(error);EditorApplication.Exit(1); }
    }
    public static void Check()
    {
        var fixture=JsonUtility.FromJson<Fixture>(File.ReadAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"dungeon-route-resources-fixture.json")));
        int skeletons=0;
        foreach(var row in fixture.assets)
        {
            Require(AssetDatabase.AssetPathToGUID(row.path)==row.guid,"exact current GUID "+row.path);
            var asset=AssetDatabase.LoadMainAssetAtPath(row.path);Require(asset,"actual import "+row.path);
            if(row.type!="MonoBehaviour")Require(asset.GetType().Name==row.type,"actual native type "+row.path+": "+asset.GetType());
            if(asset is Shader shader)
                Require(!ShaderUtil.GetShaderMessages(shader).Any(message=>message.severity==UnityEditor.Rendering.ShaderCompilerMessageSeverity.Error),"shader compile "+row.path);
            if(asset is SkeletonDataAsset skeleton)
            {
                Require(skeleton.GetSkeletonData(false)!=null,"current original skeleton payload "+row.path);skeletons++;
            }
            if(asset is SpineAtlasAsset atlas)Require(atlas.GetAtlas()!=null,"current original atlas payload "+row.path);
        }
        foreach(var row in fixture.materials)
        {
            var material=AssetDatabase.LoadAssetAtPath<Material>(row.path);Require(material&&material.shader,"actual shader reference "+row.path);
            Require(material.shader==AssetDatabase.LoadAssetAtPath<Shader>(AssetDatabase.GUIDToAssetPath(row.shader.guid)),"exact original shader binding "+row.path);
            var serialized=new SerializedObject(material);var floats=serialized.FindProperty("m_SavedProperties.m_Floats");
            foreach(var value in row.floats)
            {
                var matches=Enumerable.Range(0,floats.arraySize).Select(i=>floats.GetArrayElementAtIndex(i)).Where(p=>p.FindPropertyRelative("first").stringValue==value.name).ToArray();
                Require(matches.Length==1&&Mathf.Abs(matches[0].FindPropertyRelative("second").floatValue-value.value)<.00001f,"preserved original material float "+row.path+"/"+value.name);
            }
            var textures=serialized.FindProperty("m_SavedProperties.m_TexEnvs");
            foreach(var value in row.textures)
            {
                var matches=Enumerable.Range(0,textures.arraySize).Select(i=>textures.GetArrayElementAtIndex(i)).Where(p=>p.FindPropertyRelative("first").stringValue==value.name).ToArray();
                Require(matches.Length==1,"preserved original texture property "+row.path+"/"+value.name);
                var property=matches[0].FindPropertyRelative("second");
                Object expected=string.IsNullOrEmpty(value.guid)?null:AssetDatabase.LoadMainAssetAtPath(AssetDatabase.GUIDToAssetPath(value.guid));
                Require(property.FindPropertyRelative("m_Texture").objectReferenceValue==expected,"exact original texture binding "+row.path+"/"+value.name);
                Require(property.FindPropertyRelative("m_Scale").vector2Value==value.scale&&property.FindPropertyRelative("m_Offset").vector2Value==value.offset,"original material UV transform "+row.path+"/"+value.name);
            }
        }
        foreach(var row in fixture.controllers)
        {
            var controller=AssetDatabase.LoadAssetAtPath<AnimatorController>(row.path);
            Require(controller&&controller.layers.Length==1&&controller.parameters.Length==0&&controller.layers[0].name==row.layer,"original empty controller layer");
            var machine=controller.layers[0].stateMachine;
            Require(machine&&machine.states.Length==0&&machine.stateMachines.Length==0&&machine.anyStateTransitions.Length==0&&machine.entryTransitions.Length==0&&machine.defaultState==null,"original empty controller semantics");
        }
        foreach(var row in fixture.highTextures)
        {
            var texture=AssetDatabase.LoadAssetAtPath<Texture2D>(AssetDatabase.GUIDToAssetPath(row.guid));
            Require(texture&&texture.width==row.width&&texture.height==row.height&&texture.mipmapCount==row.mips,"Exact High loader texture dimensions and mip count "+row.guid);
        }
        Require(skeletons>0,"actual native skeleton import exercised");
        Debug.Log("Current dungeon route native resources passed: "+fixture.assets.Length+" assets, "+fixture.materials.Length+" exact material property sets and original empty controller semantics.");
    }
}
