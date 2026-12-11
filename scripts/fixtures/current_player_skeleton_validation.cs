using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Zjcs.Offline.ProfessionUI;

public static class CurrentPlayerSkeletonValidation
{
    const string Key="CurrentPlayerSkeletonValidation";
    internal static string Work=>Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
    [InitializeOnLoadMethod] static void Hook()
    {
        EditorApplication.playModeStateChanged+=state=> {
            if(state==PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Key,false))
                new GameObject("Current player packet checks").AddComponent<CurrentPlayerSkeletonRunner>();
        };
    }
    public static void Run()
    {
        if(!Application.isBatchMode)throw new InvalidOperationException("Use quiet isolated batch validation");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
        SessionState.SetBool(Key,true);EditorApplication.EnterPlaymode();
    }
    internal static void Finish(Exception error,JArray rows)
    {
        SessionState.SetBool(Key,false);
        var cases=JObject.Parse(File.ReadAllText(Path.Combine(Work,"player-skeleton-validation-cases.json")));
        File.WriteAllText(Path.Combine(Work,"player-skeleton-validation-result.json"),new JObject {
            ["passed"]=error==null,["error"]=error?.ToString(),["plan_sha256"]=cases["plan_sha256"],["observations"]=rows
        }.ToString());
        if(error!=null)Debug.LogException(error);
        else Debug.Log("[Current player skeleton packets] passed");
        EditorApplication.Exit(error==null?0:1);
    }
}

public sealed class CurrentPlayerSkeletonRunner:MonoBehaviour
{
    readonly JArray rows=new JArray();
    IEnumerator Start()
    {
        var run=Check();
        while(true) {
            object value;
            try {if(!run.MoveNext())break;value=run.Current;}
            catch(Exception error){CurrentPlayerSkeletonValidation.Finish(error,rows);yield break;}
            yield return value;
        }
        CurrentPlayerSkeletonValidation.Finish(null,rows);
    }
    static void Require(bool value,string message){if(!value)throw new InvalidDataException(message);}
    static void Finite(ProfessionNativeAppearanceSkeleton state)
    {
        for(int i=0;i<state.Source.BoneCount;i++)if(state.Pose.IsActive(i)) {
            var matrix=state.Pose.World(i);
            for(int j=0;j<16;j++)Require(!float.IsNaN(matrix[j])&&!float.IsInfinity(matrix[j]),"Finite original bone matrix");
        }
    }
    IEnumerator Check()
    {
        var cases=JObject.Parse(File.ReadAllText(Path.Combine(CurrentPlayerSkeletonValidation.Work,"player-skeleton-validation-cases.json")));
        foreach(string sex in new[]{"male","female"}) {
            var data=ProfessionNativeSkeletonData.LoadResource(sex);
            Require(data.AnimationCount>400&&data.SkinCount>500,"Complete existing player packet scope");
            var state=new ProfessionNativeAppearanceSkeleton(data);
            var physics=new ProfessionNativePlayerPhysicsPose(data);
            int clips=0,skins=0;
            foreach(string skin in data.SkinNames) {
                state.SetSkin(data.SkinCatalog.FindSkin(skin));state.SetToSetupPose();
                physics.Apply(state,null,0,false,0,false);Finite(state);skins++;
                if(skins%16==0)yield return null;
            }
            string body=(string)cases["pages"][sex]["skin"];
            state.SetSkin(data.SkinCatalog.FindSkin(body));state.SetToSetupPose();
            foreach(string clip in data.AnimationNames) {
                var channels=new ProfessionNativeAnimationChannels(data,clip,originalBezierSegments:true);
                physics.Apply(state,channels,0,false,0,false);
                physics.Apply(state,channels,Mathf.Min(.31f,channels.Duration),false,1f/60);
                Finite(state);clips++;
                if(clips%8==0)yield return null;
            }
            // The added scale/shear fields belong to this actual official cup
            // constraint. Exercise its active nonzero parameters through the
            // same producer used by character UI and scene playback.
            var special=data.Constraints.Single(c=>c.Kind=="physics"&&c.Name=="pWeapon_map_beizi_01a");
            Require(Convert.ToSingle(special.Fields["scaleX"])>0&&Convert.ToSingle(special.Fields["shearX"])>0,"Current axial scale and shear fields");
            var motion=new ProfessionNativeAnimationChannels(data,"map/idle_01",originalBezierSegments:true);
            for(int frame=0;frame<121;frame++) {
                physics.Apply(state,motion,frame/60f,true,frame==0?0:1f/60);Finite(state);
                if(frame%30==0)yield return null;
            }
            using(var mesh=new ProfessionNativeMeshBatches(data.SlotCount)) {
                mesh.Build(state.Pose,state.CreateDrawSlots(),allowConcaveClipping:true);
                Require(mesh.Batches.Count>0,"Production native mesh batches");
                var texture=AssetDatabase.LoadAssetAtPath<Texture2D>((string)cases["pages"][sex]["texture"]);
                Require(texture,"Current installed body texture imports");
                var camera=new GameObject("Player body capture",typeof(Camera)).GetComponent<Camera>();
                camera.transform.position=new Vector3(0,0,-10);camera.orthographic=true;
                camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.11f,.14f,.19f);
                var target=new RenderTexture(450,600,24);camera.targetTexture=target;
                var objects=new List<GameObject>();Bounds bounds=default;bool found=false;int vertices=0;
                foreach(var batch in mesh.Batches) {
                    Require(batch.Page==body,"Selected official skin uses its installed atlas page");
                    var obj=new GameObject("Original body mesh",typeof(MeshFilter),typeof(MeshRenderer));
                    obj.GetComponent<MeshFilter>().sharedMesh=batch.Mesh;
                    var material=new Material(Shader.Find("Sprites/Default"));material.mainTexture=texture;
                    obj.GetComponent<MeshRenderer>().sharedMaterial=material;objects.Add(obj);
                    var b=batch.Mesh.bounds;if(!found){bounds=b;found=true;}else bounds.Encapsulate(b);
                    vertices+=batch.Mesh.vertexCount;
                }
                camera.transform.position=new Vector3(bounds.center.x,bounds.center.y,-10);
                camera.orthographicSize=Mathf.Max(bounds.extents.y,bounds.extents.x/.75f)*1.25f;
                yield return null;camera.Render();
                var previous=RenderTexture.active;RenderTexture.active=target;
                var image=new Texture2D(450,600,TextureFormat.RGBA32,false);image.ReadPixels(new Rect(0,0,450,600),0,0);image.Apply();RenderTexture.active=previous;
                var colors=image.GetPixels32();var background=colors[0];int visible=colors.Count(c=>Math.Abs(c.r-background.r)+Math.Abs(c.g-background.g)+Math.Abs(c.b-background.b)>30);
                Require(visible>1000,"Actual current player body pixels rendered");
                File.WriteAllBytes(Path.Combine(CurrentPlayerSkeletonValidation.Work,sex+"-current-body.png"),image.EncodeToPNG());
                rows.Add(new JObject {["sex"]=sex,["animations"]=clips,["skins"]=skins,["vertices"]=vertices,["rendered_pixels"]=visible,["scale_shear_frames"]=121});
                foreach(var obj in objects)Destroy(obj);Destroy(camera.gameObject);Destroy(target);Destroy(image);
            }
            Require(ReferenceEquals(data,ProfessionNativeSkeletonData.LoadResource(sex)),"Source cache reuse");
            var independent=ProfessionNativeSkeletonData.Load(Resources.Load<TextAsset>("ProfessionUI/NativeSkeletons/"+sex).bytes);
            Require(independent.SkeletonSha256==data.SkeletonSha256&&independent.AtlasSha256==data.AtlasSha256,"Fresh source decoding restores identical data");
        }
    }
}
