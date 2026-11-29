using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using Spine;
using Spine.Unity;

public static class CurrentDungeonRouteAnimationsValidation
{
    [Serializable] sealed class Fixture { public Clip[] clips; public string[] strings,baseAnimations; public string skeleton; }
    [Serializable] sealed class Clip { public string name,resource,guid; public float duration; }
    static void Require(bool condition,string reason) { if(!condition)throw new InvalidOperationException(reason); }
    static bool Finite(float value) => !float.IsNaN(value)&&!float.IsInfinity(value);
    public static void Run()
    {
        try { Check();EditorApplication.Exit(0); }
        catch(Exception error) { Debug.LogException(error);EditorApplication.Exit(1); }
    }
    static void Check()
    {
        var fixture=JsonUtility.FromJson<Fixture>(File.ReadAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"dungeon-route-animations-fixture.json")));
        var asset=AssetDatabase.LoadAssetAtPath<SkeletonDataAsset>(fixture.skeleton);
        Require(asset,"Current native route skeleton imported");
        var data=asset.GetSkeletonData(false);
        Debug.Log("Current route base animations: "+string.Join(",",data.Animations.Select(a=>a.Name)));
        Require(data.Animations.Select(a=>a.Name).SequenceEqual(fixture.baseAnimations),"Exact original base animations compared with independent decoder");
        var reader=new SkeletonBinary(new AtlasAttachmentLoader(asset.atlasAssets.Where(a=>a).Select(a=>a.GetAtlas()).ToArray())) { Scale=asset.scale };
        int poses=0,checks=0;
        foreach(var row in fixture.clips)
        {
            var text=Resources.Load<TextAsset>(row.resource);
            Require(text&&AssetDatabase.AssetPathToGUID(AssetDatabase.GetAssetPath(text))==row.guid,"Current split resource "+row.name);
            var animation=reader.ReadAnimationFromByteArray(text.bytes,fixture.strings,data);
            Require(animation.Name==row.name&&Finite(animation.Duration)&&Mathf.Abs(animation.Duration-row.duration)<.00001f,"Original split animation name/duration "+row.name);
            foreach(float fraction in new[]{0f,.5f,1f})
            {
                var skeleton=new Skeleton(data);
                animation.Apply(skeleton,0,animation.Duration*fraction,false,null,1,MixBlend.Setup,MixDirection.In);
                skeleton.UpdateWorldTransform(Skeleton.Physics.Pose);
                foreach(var bone in skeleton.Bones)
                {
                    Require(Finite(bone.A)&&Finite(bone.B)&&Finite(bone.C)&&Finite(bone.D)&&Finite(bone.WorldX)&&Finite(bone.WorldY),"Finite original pose "+row.name+"/"+bone.Data.Name);
                    checks++;
                }
                poses++;
            }
        }
        Debug.Log("Current dungeon route split animations decoded: "+fixture.clips.Length+" original clips, "+poses+" poses, "+checks+" finite bone transforms.");
        Debug.Log("Current dungeon route split animations passed.");
    }
}
