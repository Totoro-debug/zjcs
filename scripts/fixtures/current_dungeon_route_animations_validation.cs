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
    [Serializable] sealed class Clip { public string name,resource,guid,sourceGuid,address; public float duration; }
    static void Require(bool condition,string reason) { if(!condition)throw new InvalidOperationException(reason); }
    static bool Finite(float value) => !float.IsNaN(value)&&!float.IsInfinity(value);
    public static void Run()
    {
        try { Check();EditorApplication.Exit(0); }
        catch(Exception error) { Debug.LogException(error);EditorApplication.Exit(1); }
    }
    public static void Render()
    {
        try { Check();CurrentDungeonRouteResourcesValidation.Check();RenderSkins();EditorApplication.Exit(0); }
        catch(Exception error) { Debug.LogException(error);EditorApplication.Exit(1); }
    }
    static void RenderSkins()
    {
        string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        var fixture=JsonUtility.FromJson<Fixture>(File.ReadAllText(Path.Combine(work,"dungeon-route-animations-fixture.json")));
        var asset=AssetDatabase.LoadAssetAtPath<SkeletonDataAsset>(fixture.skeleton);
        var material=AssetDatabase.LoadAssetAtPath<Material>("Assets/CurrentDungeonNativeAssets/Materials/Spine/SkeletonGraphicDye_0.mat");
        Require(asset&&material,"Exact current skeleton and UI material");
        var camera=new GameObject("Current route skeleton render camera").AddComponent<Camera>();
        camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.08f,.1f,.14f);
        var target=new RenderTexture(480,640,24);camera.targetTexture=target;
        var canvas=new GameObject("Current route skeleton render canvas",typeof(RectTransform),typeof(Canvas)).GetComponent<Canvas>();
        canvas.renderMode=RenderMode.ScreenSpaceCamera;canvas.worldCamera=camera;canvas.planeDistance=10;
        var graphic=SkeletonGraphic.NewSkeletonGraphicGameObject(asset,canvas.transform,material);
        graphic.allowMultipleCanvasRenderers=true;
        var data=asset.GetSkeletonData(false);
        var reader=new SkeletonBinary(new AtlasAttachmentLoader(asset.atlasAssets.Where(a=>a).Select(a=>a.GetAtlas()).ToArray())){Scale=asset.scale};
        var row=fixture.clips.Single(c=>c.name=="map/happy_01");
        var animation=reader.ReadAnimationFromByteArray(Resources.Load<TextAsset>(row.resource).bytes,fixture.strings,data);
        foreach(string skin in new[]{"body_8401","body_8402","body_8404"})
        {
            graphic.Skeleton.SetSkin(skin);graphic.Skeleton.SetToSetupPose();
            animation.Apply(graphic.Skeleton,0,animation.Duration*.5f,false,null,1,MixBlend.Setup,MixDirection.In);
            graphic.Skeleton.UpdateWorldTransform(Skeleton.Physics.Pose);
            float[] buffer=null;
            graphic.Skeleton.GetBounds(out float x,out float y,out float width,out float height,ref buffer);
            Require(Finite(width)&&Finite(height)&&width>0&&height>0,"Original skin has geometry "+skin);
            float scale=Mathf.Min(400/width,540/height);
            graphic.rectTransform.localScale=Vector3.one*(scale/canvas.referencePixelsPerUnit);
            graphic.rectTransform.anchoredPosition=new Vector2(-(x+width*.5f)*scale,-(y+height*.5f)*scale);
            graphic.UpdateMesh();Canvas.ForceUpdateCanvases();camera.Render();
            var previous=RenderTexture.active;RenderTexture.active=target;
            var pixels=new Texture2D(480,640,TextureFormat.RGBA32,false);
            pixels.ReadPixels(new Rect(0,0,480,640),0,0);pixels.Apply();
            var colors=pixels.GetPixels32();var background=colors[0];
            Require(colors.Count(c=>Math.Abs(c.r-background.r)+Math.Abs(c.g-background.g)+Math.Abs(c.b-background.b)>60)>1000,"Actual current skin produces visible pixels "+skin);
            File.WriteAllBytes(Path.Combine(work,"current-route-skeleton-"+skin+".png"),pixels.EncodeToPNG());
            RenderTexture.active=previous;UnityEngine.Object.DestroyImmediate(pixels);
        }
        UnityEngine.Object.DestroyImmediate(canvas.gameObject);UnityEngine.Object.DestroyImmediate(camera.gameObject);UnityEngine.Object.DestroyImmediate(target);
        Debug.Log("Current route original skeleton rendering passed: three original skins with exact native UI material, atlas and split animation.");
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
        var catalog=Resources.Load<ScriptableObject>("Dungeons/RouteAnimations/catalog");
        Require(catalog,"Current generic animation catalog imported");
        var entries=new SerializedObject(catalog).FindProperty("Entries");
        Require(entries.arraySize==fixture.clips.Length,"Complete original animation catalog membership");
        int poses=0,checks=0;
        for(int index=0;index<fixture.clips.Length;index++)
        {
            var row=fixture.clips[index];
            var text=Resources.Load<TextAsset>(row.resource);
            Require(text&&AssetDatabase.AssetPathToGUID(AssetDatabase.GetAssetPath(text))==row.guid,"Current split resource "+row.name);
            var entry=entries.GetArrayElementAtIndex(index);
            Require(entry.FindPropertyRelative("AssetGuid").stringValue==row.sourceGuid&&entry.FindPropertyRelative("Path").stringValue==row.address&&entry.FindPropertyRelative("Asset").objectReferenceValue==text,"Exact original animation address/GUID binding "+row.name);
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
