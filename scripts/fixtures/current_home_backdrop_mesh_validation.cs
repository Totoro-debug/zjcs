using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Animations;
using UnityEngine.Playables;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Object=UnityEngine.Object;

[InitializeOnLoad]
public static class CurrentHomeBackdropMeshValidation
{
    const string Key="CurrentHomeBackdropMesh";
    static CurrentHomeBackdropMeshValidation()
    {
        EditorApplication.playModeStateChanged+=state=>{if(state==PlayModeStateChange.EnteredPlayMode&&SessionState.GetBool(Key,false))new GameObject(Key).AddComponent<CurrentHomeBackdropMeshRunner>();};
        EditorApplication.update+=()=>{if(SessionState.GetBool(Key,false)&&EditorApplication.timeSinceStartup>SessionState.GetFloat(Key+".Deadline",float.MaxValue))Finish(new TimeoutException("Current backdrop rendering timed out"));};
    }
    public static void Run()
    {
        var work=Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"));
        if(!Path.GetFullPath(Application.dataPath).StartsWith(work+Path.DirectorySeparatorChar))throw new InvalidOperationException("Owned isolated project required");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
        SessionState.SetBool(Key,true);SessionState.SetFloat(Key+".Deadline",(float)EditorApplication.timeSinceStartup+180);EditorApplication.EnterPlaymode();
    }
    public static void Finish(Exception error)
    {
        SessionState.SetBool(Key,false);
        if(error==null)Debug.Log("CURRENT_HOME_BACKDROP_MESH_PASSED: exact existing background, two original mesh dependencies, ten changed renderers, all twenty particle systems, native clip playback and actual dawn/noon/sunset/night rendering; isolated scope.");else Debug.LogException(error);
        EditorApplication.Exit(error==null?0:1);
    }
}
public sealed class CurrentHomeBackdropMeshRunner:MonoBehaviour
{
    Camera cameraView;RenderTexture target;int errors;
    readonly List<GameObject> roots=new List<GameObject>();readonly List<AnimationClipPlayable> clips=new List<AnimationClipPlayable>();
    PlayableGraph graph;
    IEnumerator Start()
    {
        Application.runInBackground=true;AudioListener.volume=0;
        Application.logMessageReceived+=(text,stack,type)=>{if(type==LogType.Error||type==LogType.Assert||type==LogType.Exception)errors++;};
        var steps=new Stack<IEnumerator>();steps.Push(Check());
        while(steps.Count>0)
        {
            bool next;object current=null;
            try{next=steps.Peek().MoveNext();if(next)current=steps.Peek().Current;}
            catch(Exception error){Cleanup();CurrentHomeBackdropMeshValidation.Finish(error);yield break;}
            if(!next){steps.Pop();continue;}if(current is IEnumerator nested){steps.Push(nested);continue;}yield return current;
        }
        Cleanup();CurrentHomeBackdropMeshValidation.Finish(errors==0?null:new Exception("Unexpected runtime errors: "+errors));
    }
    IEnumerator Check()
    {
        var fixture=JObject.Parse(File.ReadAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"home-backdrop-mesh-fixture.json")));
        var pipeline=AssetDatabase.LoadAssetAtPath<RenderPipelineAsset>((string)fixture["pipeline"]);Require(pipeline,"actual production pipeline loads");
        GraphicsSettings.defaultRenderPipeline=pipeline;QualitySettings.renderPipeline=pipeline;
        cameraView=new GameObject("CurrentBackdropCamera",typeof(Camera)).GetComponent<Camera>();cameraView.tag="MainCamera";
        cameraView.orthographic=true;cameraView.nearClipPlane=.1f;cameraView.farClipPlane=10000;cameraView.clearFlags=CameraClearFlags.SolidColor;cameraView.backgroundColor=Color.black;
        target=new RenderTexture(450,800,24);target.Create();cameraView.targetTexture=target;
        graph=PlayableGraph.Create("Original current backdrop clips");graph.SetTimeUpdateMode(DirectorUpdateMode.Manual);
        foreach(var pair in fixture["pairs"])
        {
            var prefab=AssetDatabase.LoadAssetAtPath<GameObject>((string)pair["prefab"]);var clip=AssetDatabase.LoadAssetAtPath<AnimationClip>((string)pair["clip"]);Require(prefab&&clip,"native prefab/clip bindings load");
            var root=Object.Instantiate(prefab);roots.Add(root);
            foreach(var component in root.GetComponentsInChildren<MonoBehaviour>(true))
            {
                Require(component,"no missing original component");if(component.GetType().Name=="HomeCameraFollower")component.GetType().GetField("Target").SetValue(component,cameraView.transform);
            }
            var output=AnimationPlayableOutput.Create(graph,clip.name,root.GetComponent<Animator>());var mixer=AnimationMixerPlayable.Create(graph,2);output.SetSourcePlayable(mixer);
            var playable=AnimationClipPlayable.Create(graph,clip);graph.Connect(playable,0,mixer,0);mixer.SetInputWeight(0,1);clips.Add(playable);
        }
        Require(roots.Count==3,"only existing day/night lights and selected background root");
        var background=roots[2];var sky=background.transform.Find("Bg/Back_Bg").GetComponent<SpriteRenderer>();Require(sky&&sky.sprite&&sky.sharedMaterial,"native sky material and sprite load");
        var bounds=sky.bounds;cameraView.transform.position=new Vector3(bounds.center.x,bounds.center.y,-3000);cameraView.orthographicSize=Mathf.Max(bounds.extents.y,bounds.extents.x/cameraView.aspect)*.65f;
        ShaderUtil.allowAsyncCompilation=false;
        graph.Play();yield return null;yield return null;
        var particles=background.transform.Find("FX_Star").GetComponentsInChildren<ParticleSystem>(true);Require(particles.Length==20,"twenty original systems preserved");
        var renderers=particles.Select(p=>p.GetComponent<ParticleSystemRenderer>()).Where(r=>r.renderMode==ParticleSystemRenderMode.Mesh).ToArray();Require(renderers.Length==10,"ten actual current mesh renderers");
        var wanted=fixture["meshes"].Select(row=>(string)row).OrderBy(x=>x).ToArray();
        Require(renderers.Select(r=>AssetDatabase.AssetPathToGUID(AssetDatabase.GetAssetPath(r.mesh))).Distinct().OrderBy(x=>x).SequenceEqual(wanted),"both exact current required meshes bound");
        foreach(var renderer in renderers){Require(renderer.mesh&&renderer.mesh.vertexCount>0&&renderer.mesh.subMeshCount>0&&renderer.mesh.GetIndexCount(0)>0,"original complete mesh buffers import");Require(renderer.flip==new Vector3(0,1,0),"native flip preserved");Require(renderer.sharedMaterial&&renderer.sharedMaterial.shader.isSupported,"native particle shader supported");}
        Color noon=Color.clear,night=Color.clear;
        foreach(int hour in new[]{6,12,18,21})
        {
            foreach(var clip in clips)clip.SetTime((double)fixture["duration"]*hour/24.0);graph.Evaluate();yield return null;
            foreach(var particle in particles)if(particle.gameObject.activeInHierarchy){particle.Stop(true,ParticleSystemStopBehavior.StopEmittingAndClear);particle.useAutoRandomSeed=false;particle.randomSeed=17;particle.Simulate(4,true,true,true);}
            yield return null;
            foreach(var lightRoot in roots.Take(2))foreach(var renderer in lightRoot.GetComponentsInChildren<Renderer>(true))renderer.enabled=false;
            Render();var texture=Read();
            var pixels=texture.GetPixels32();Require(pixels.Count(p=>p.r+p.g+p.b>15)>pixels.Length/20,"native backdrop renders visible pixels");
            var sample=texture.GetPixel(texture.width/2,texture.height/2);if(hour==12)noon=sample;if(hour==21)night=sample;
            File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"backdrop-mesh-"+hour+".png"),texture.EncodeToPNG());Object.Destroy(texture);
        }
        Require(Mathf.Abs(noon.r-night.r)+Mathf.Abs(noon.g-night.g)+Mathf.Abs(noon.b-night.b)>.05f,"actual native clips change noon/night render");
        foreach(var renderer in renderers)
        {
            var particle=renderer.GetComponent<ParticleSystem>();particle.gameObject.SetActive(true);particle.Simulate(5,true,true,true);
            Require(particle.particleCount>0,"current native star emission produces particles: "+particle.name);
            var mesh=new Mesh();renderer.BakeMesh(mesh,cameraView,true);Require(mesh.vertexCount>0,"current star mesh produces actual render geometry: "+particle.name);Object.Destroy(mesh);
        }
        foreach(var lightRoot in roots.Take(2))foreach(var renderer in lightRoot.GetComponentsInChildren<Renderer>(true))renderer.enabled=false;
        var focus=renderers.First();cameraView.transform.position=new Vector3(focus.bounds.center.x,focus.bounds.center.y,-3000);cameraView.orthographicSize=Mathf.Max(.2f,focus.bounds.extents.y*1.2f);
        Render();var detail=Read();File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"backdrop-mesh-stars.png"),detail.EncodeToPNG());Object.Destroy(detail);
    }
    void Render()=>RenderPipeline.SubmitRenderRequest(cameraView,new UniversalRenderPipeline.SingleCameraRequest{destination=target});
    Texture2D Read(){var previous=RenderTexture.active;RenderTexture.active=target;var texture=new Texture2D(target.width,target.height,TextureFormat.RGB24,false);texture.ReadPixels(new Rect(0,0,target.width,target.height),0,0);texture.Apply();RenderTexture.active=previous;return texture;}
    void Cleanup(){if(graph.IsValid())graph.Destroy();foreach(var root in roots)if(root)Object.Destroy(root);if(target){target.Release();Object.Destroy(target);}if(cameraView)Object.Destroy(cameraView.gameObject);}
    static void Require(bool value,string message){if(!value)throw new InvalidOperationException(message);}
}
