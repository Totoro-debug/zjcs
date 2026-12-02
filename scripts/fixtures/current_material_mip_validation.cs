using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Object = UnityEngine.Object;

public static class CurrentMaterialMipValidation
{
    const string Pending="CurrentMaterialMipValidation.Pending";
    [Serializable] sealed class Fixture { public TextureExpected[] textures; public MaterialExpected[] materials; public ParticleExpected[] particles; }
    [Serializable] sealed class Settings { public int m_FilterMode,m_Aniso,m_WrapU,m_WrapV,m_WrapW; public float m_MipBias; }
    [Serializable] sealed class Mip { public int level,width,height,rgba_size; public string rgba_sha256; }
    [Serializable] sealed class TextureExpected { public string path,pixels_sha256; public int width,height,format; public bool readable; public Settings settings; public Mip[] mips; }
    [Serializable] sealed class MaterialExpected { public string path,guid; }
    [Serializable] sealed class ParticleExpected { public string path,material; }
    [Serializable] sealed class Result { public bool passed; public int textures,mips,materials,particles,visibleMaterialPixels,visibleParticlePixels,lifecycleChecks; public string error; }
    static readonly Result result=new Result();
    static IEnumerator steps;
    static double deadline;
    static bool unexpected;
    static string Work=>Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
    static void Require(bool value,string message) { if(!value)throw new InvalidOperationException("Current material mip validation: "+message); }
    static string Hash(byte[] bytes) { using(var h=SHA256.Create())return BitConverter.ToString(h.ComputeHash(bytes)).Replace("-","").ToLowerInvariant(); }
    [InitializeOnLoadMethod] static void Initialize()
    {
        EditorApplication.playModeStateChanged+=state=>{
            if(state==PlayModeStateChange.EnteredPlayMode&&SessionState.GetBool(Pending,false))EditorApplication.delayCall+=Begin;
        };
        if(EditorApplication.isPlaying&&SessionState.GetBool(Pending,false))EditorApplication.delayCall+=Begin;
    }
    public static void Run()
    {
        Require(!string.IsNullOrEmpty(Work)&&Directory.Exists(Work),"isolated output directory");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
        SessionState.SetBool(Pending,true);EditorApplication.EnterPlaymode();
    }
    static void Begin()
    {
        if(!SessionState.GetBool(Pending,false))return;
        SessionState.SetBool(Pending,false);Application.runInBackground=true;AudioListener.volume=0;
        Application.logMessageReceived+=Observe;steps=Check();deadline=EditorApplication.timeSinceStartup+600;
        EditorApplication.update+=Advance;
    }
    static void Observe(string message,string trace,LogType type)
    { if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)unexpected=true; }
    static void Advance()
    {
        try
        {
            Require(EditorApplication.timeSinceStartup<deadline,"deadline");
            if(steps.MoveNext()) { EditorApplication.QueuePlayerLoopUpdate();return; }
            Require(!unexpected,"no runtime or graphics errors");result.passed=true;Finish(0);
        }
        catch(Exception e) { result.error=e.ToString();Debug.LogException(e);Finish(1); }
    }
    static void Finish(int code)
    {
        EditorApplication.update-=Advance;Application.logMessageReceived-=Observe;
        (steps as IDisposable)?.Dispose();steps=null;
        File.WriteAllText(Path.Combine(Work,"material-mip-result.json"),JsonUtility.ToJson(result,true));
        Debug.Log("Current material mip validation result: "+JsonUtility.ToJson(result));EditorApplication.Exit(code);
    }
    static IEnumerator Check()
    {
        var fixture=JsonUtility.FromJson<Fixture>(File.ReadAllText(Path.Combine(Work,"material-mip-fixture.json")));
        Require(fixture.textures.Length==6&&fixture.materials.Length==7&&fixture.particles.Length==5,"complete selected scope");
        Require(SystemInfo.supportsAsyncGPUReadback,"GPU readback support");
        foreach(var expected in fixture.textures)
        {
            var texture=AssetDatabase.LoadAssetAtPath<Texture2D>(expected.path);
            Require(texture&&texture.width==expected.width&&texture.height==expected.height&&texture.mipmapCount==expected.mips.Length
                &&(int)texture.format==expected.format&&texture.isReadable==expected.readable,expected.path+" import/dimensions/format/readability");
            Require((int)texture.filterMode==expected.settings.m_FilterMode&&texture.anisoLevel==expected.settings.m_Aniso
                &&(int)texture.wrapModeU==expected.settings.m_WrapU&&(int)texture.wrapModeV==expected.settings.m_WrapV
                &&(int)texture.wrapModeW==expected.settings.m_WrapW&&Math.Abs(texture.mipMapBias-expected.settings.m_MipBias)<.000001f,expected.path+" sampler");
            using(var all=new MemoryStream())
            {
                foreach(var mip in expected.mips)
                {
                    var request=AsyncGPUReadback.Request(texture,mip.level,(TextureFormat)expected.format);request.WaitForCompletion();
                    Require(!request.hasError,expected.path+" GPU upload "+mip.level);
                    var bytes=request.GetData<byte>().ToArray();Require(bytes.Length==mip.rgba_size&&Hash(bytes)==mip.rgba_sha256,expected.path+" exact GPU mip "+mip.level);
                    all.Write(bytes,0,bytes.Length);result.mips++;
                }
                Require(Hash(all.ToArray())==expected.pixels_sha256,expected.path+" complete GPU chain");
            }
            result.textures++;yield return null;
        }
        const string pipelineFolder="Assets/Official/World/Map/13/NativePipeline";
        foreach(var guid in AssetDatabase.FindAssets("t:ScriptableObject",new[]{pipelineFolder}))
            foreach(var asset in AssetDatabase.LoadAllAssetsAtPath(AssetDatabase.GUIDToAssetPath(guid)))
                if(asset is ScriptableObject)ResourceReloader.ReloadAllNullIn(asset,"Packages/com.unity.render-pipelines.universal");
        var pipeline=AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>(pipelineFolder+"/UniversalRenderPipeline.asset");
        Require(pipeline,"actual project native pipeline");GraphicsSettings.renderPipelineAsset=pipeline;QualitySettings.renderPipeline=null;
        ShaderUtil.allowAsyncCompilation=false;
        var cameraObject=new GameObject("Offscreen original material camera");var camera=cameraObject.AddComponent<Camera>();
        camera.orthographic=true;camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=Color.clear;camera.cullingMask=1<<30;
        camera.nearClipPlane=.01f;camera.farClipPlane=1000;
        var target=new RenderTexture(384,384,24,RenderTextureFormat.ARGB32);target.Create();camera.targetTexture=target;
        var mesh=Quad();
        foreach(var expected in fixture.materials)
        {
            var material=AssetDatabase.LoadAssetAtPath<Material>(expected.path);
            Require(material&&AssetDatabase.AssetPathToGUID(expected.path)==expected.guid,expected.path+" original binding");
            Require(material.shader&&material.shader.isSupported&&!ShaderUtil.ShaderHasError(material.shader),expected.path+" current Shader compilation");
            var go=new GameObject("Original material "+material.name,typeof(MeshFilter),typeof(MeshRenderer));go.layer=30;
            go.GetComponent<MeshFilter>().sharedMesh=mesh;go.GetComponent<MeshRenderer>().sharedMaterial=material;
            camera.transform.position=new Vector3(0,0,-10);camera.orthographicSize=1.2f;
            int visible=0;
            for(int frame=0;frame<4;frame++)
            {
                yield return null;visible=Math.Max(visible,Capture(camera,target,"material-"+result.materials+"-"+frame+".png"));
            }
            Require(visible>4,expected.path+" actual current Material render");
            result.visibleMaterialPixels+=visible;result.materials++;Object.DestroyImmediate(go);
        }
        foreach(var expected in fixture.particles)
        {
            var prefab=AssetDatabase.LoadAssetAtPath<GameObject>(expected.path);Require(prefab,expected.path+" original particle import");
            var go=Object.Instantiate(prefab);go.layer=30;
            var particle=go.GetComponent<ParticleSystem>();var renderer=go.GetComponent<ParticleSystemRenderer>();
            Require(particle&&renderer&&go.GetComponents<Component>().Length==3,expected.path+" exact native particle component boundary");
            Require(renderer.sharedMaterial==AssetDatabase.LoadAssetAtPath<Material>(expected.material),expected.path+" current Material reference");
            int visible=0,live=0;float liveTime=.15f;
            var main=particle.main;float lifetime=main.startLifetime.constantMax;
            float start=main.startDelay.constantMax+(particle.emission.burstCount>0?particle.emission.GetBurst(0).time:0);
            var times=new[]{.15f,.4f,.8f,1.2f,2f,3f}.Concat(new[]{.1f,.25f,.5f,.75f}.Select(f=>start+lifetime*f)).Distinct().OrderBy(t=>t);
            foreach(float time in times)
            {
                go.SetActive(true);particle.Play(true);particle.Simulate(time,true,true,true);
                if(particle.particleCount>live) { live=particle.particleCount;liveTime=time; }
                particle.Pause(true);yield return null;
                var bounds=renderer.bounds;
                camera.transform.position=bounds.center-new Vector3(0,0,100);camera.orthographicSize=Math.Max(.15f,Math.Max(bounds.size.x,bounds.size.y)*.65f);
                visible=Math.Max(visible,Capture(camera,target,"particle-"+result.particles+"-"+time.ToString("0.000",System.Globalization.CultureInfo.InvariantCulture)+".png"));
            }
            Debug.Log(expected.path+" source replay: lifetime="+lifetime+" start="+start+" peakParticles="+live+" visiblePixels="+visible);
            Require(live>0&&visible>4,expected.path+" actual original emission and render");
            go.SetActive(false);particle.Stop(true,ParticleSystemStopBehavior.StopEmittingAndClear);Require(particle.particleCount==0,"particle clear");
            go.SetActive(true);particle.Play(true);particle.Simulate(liveTime,true,true,true);Require(particle.particleCount>0,"particle reactivate/replay at observed emission time");
            result.lifecycleChecks+=2;result.visibleParticlePixels+=visible;result.particles++;Object.DestroyImmediate(go);yield return null;
        }
        Object.DestroyImmediate(mesh);camera.targetTexture=null;target.Release();Object.DestroyImmediate(target);Object.DestroyImmediate(cameraObject);
    }
    static Mesh Quad()
    {
        var mesh=new Mesh();mesh.vertices=new[]{new Vector3(-1,-1),new Vector3(-1,1),new Vector3(1,1),new Vector3(1,-1)};
        mesh.triangles=new[]{0,1,2,2,3,0};mesh.colors=Enumerable.Repeat(Color.white,4).ToArray();
        var uv=new List<Vector4>{new Vector4(0,0,0,0),new Vector4(0,1,0,0),new Vector4(1,1,0,0),new Vector4(1,0,0,0)};
        mesh.SetUVs(0,uv);mesh.SetUVs(1,uv);mesh.SetUVs(2,uv);mesh.normals=Enumerable.Repeat(Vector3.back,4).ToArray();
        mesh.tangents=Enumerable.Repeat(new Vector4(1,0,0,1),4).ToArray();mesh.RecalculateBounds();return mesh;
    }
    static int Capture(Camera camera,RenderTexture target,string name)
    {
        camera.Render();var prior=RenderTexture.active;RenderTexture.active=target;
        var texture=new Texture2D(target.width,target.height,TextureFormat.RGBA32,false);texture.ReadPixels(new Rect(0,0,target.width,target.height),0,0);texture.Apply();
        RenderTexture.active=prior;int visible=texture.GetPixels32().Count(p=>p.r>3||p.g>3||p.b>3);
        File.WriteAllBytes(Path.Combine(Work,name),texture.EncodeToPNG());Object.DestroyImmediate(texture);return visible;
    }
}
