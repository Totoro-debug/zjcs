using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.BattleStatusPlayables;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.StorySourceFade;
using Zjcs.Offline.BattleNativePlayables;

// The fixture supplies status storage and the entity boundary. Production
// managed views, playable manager, FIFO pools, leaves and shaders execute intact.
public static class CurrentConquerorGraphValidation
{
    private const string PendingKey="CurrentConquerorGraphValidation.Pending";
    private const bool ExpectVisuals=true;
    private static IEnumerator running;
    private static double deadline;
    [InitializeOnLoadMethod]
    private static void ResumeAfterDomainReload()
    {
        EditorApplication.playModeStateChanged+=state=>{
            if(state==PlayModeStateChange.EnteredPlayMode&&SessionState.GetBool(PendingKey,false))
                EditorApplication.delayCall+=RunPlaying;
        };
        if(EditorApplication.isPlaying&&SessionState.GetBool(PendingKey,false))EditorApplication.delayCall+=RunPlaying;
    }
    private sealed class State : IFightStatusPlayableState
    {
        public int StackedCount => 1;
        public bool CanStackCount => false;
        public bool Forbidden { get; private set; }
        public event Action<IFightStatusPlayableState,int,int> OnStatusStackUpdate;
        public event Action<IFightStatusPlayableState> OnInvoked;
        public event Action<IFightStatusPlayableState,bool> OnForbiddenChanged;
        public void SetForbidden(bool value) { bool old=Forbidden; Forbidden=value; OnForbiddenChanged?.Invoke(this,old); }
    }
    private sealed class Data : ECViewEntityData
    {
        public readonly State State = new State();
        public override int ClassId => 24235;
        public override EcEntityIdentifier Id => new EcEntityIdentifier(1,1);
        public override T GetComponent<T>() => State is T value ? value : default;
    }
    private sealed class Context : IFightStatusPlayableContext, ICurrentFightStatusPlayableContext
    {
        public IFightStatusPlayableState State { get; set; }
        public GameObject Owner { get; set; }
        public GameObject Creator => Owner;
        public GameObject Master => Owner;
        public MyFightStatusAgent Agent { get; set; }
        public int? ShareId => null;
        public bool HasIcon => true;
        public ICurrentFightStatusPlayableView CurrentPlayableView { get; set; }
    }
    private sealed class Bridge : IECViewBridge
    {
        public GameObject GameObject { get; set; }
        public ECViewDriver Driver;
        public IServiceProvider ServiceProvider => null;
        public CancellationToken DestroyCancellationToken => CancellationToken.None;
        public IClientVisibilitySupporter ClientVisibilitySupporter => null;
        public IEntityFadeAnimationBridge EntityFadeAnimationBridge => null;
        public long StartCoroutine(IEnumerator execution) => throw new InvalidOperationException("Unexpected coroutine in status fixture");
        public void StopCoroutine(long id) { }
        public T GetView<T>() where T:class,IECView => Driver.GetView<T>();
    }
    public static void Run()
    {
        SessionState.SetBool(PendingKey,true);
        if(EditorApplication.isPlaying)RunPlaying();else EditorApplication.EnterPlaymode();
    }
    private static void RunPlaying()
    {
        if(!SessionState.GetBool(PendingKey,false))return;
        SessionState.SetBool(PendingKey,false);
        string work=Path.GetFullPath(Path.Combine(Application.dataPath,"../.."));
        File.Delete(Path.Combine(work,"conqueror-result.json"));
        running=Steps(work);
        deadline=EditorApplication.timeSinceStartup+120;
        EditorApplication.update+=Advance;
    }
    private static void Advance()
    {
        try
        {
            if(EditorApplication.timeSinceStartup>deadline)throw new TimeoutException("Status graph fixture did not finish");
            if(running.MoveNext())return;
            EditorApplication.update-=Advance;running=null;EditorApplication.Exit(0);
        }
        catch(Exception exception)
        {
            EditorApplication.update-=Advance;
            (running as IDisposable)?.Dispose();running=null;
            Debug.LogException(exception);EditorApplication.Exit(1);
        }
    }
    private static IEnumerator Steps(string work)
    {
            var prefab=Resources.Load<GameObject>("Combat/ConquerorGraphs/Prefabs/EcEntity/Fight/FightSkill/24235/24235");
            if (!prefab) throw new Exception("Current status resource is missing");
            var host=new GameObject("Conqueror validation"); host.SetActive(false);
            var instance=UnityEngine.Object.Instantiate(prefab,host.transform);
            foreach(var transform in instance.GetComponentsInChildren<Transform>(true))
                if(GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(transform.gameObject)!=0)
                    throw new Exception("Current status has a missing component");
            var driver=instance.GetComponentInChildren<ECViewDriver>(true);
            var view=driver ? driver.GetView<ECFightStatusPlayableView>() : null;
            if(view==null)throw new Exception("Current managed status view did not deserialize");
            var declared=new HashSet<GameObject>();view.TryGetPlayables(ref declared);
            if(ExpectVisuals&&declared.Count==0)throw new Exception("Current status lost its playable references");
            if(!ExpectVisuals&&declared.Count!=0)throw new Exception("Original nonvisual status gained a playable reference");
            var unit=new GameObject("Status owner");unit.transform.SetParent(host.transform);
            unit.AddComponent<MyEntity>();var agent=unit.AddComponent<MyFightStatusAgent>();
            var data=new Data();instance.GetComponent<MyEntity>().Entity=data;
            using(var scope=new OfflineBattleNativePlayableScope(null,null))
            {
                int started=0;scope.NativePlayableStarted+=(source,value)=>started++;
                var context=new Context { State=data.State,Owner=unit,Agent=agent,CurrentPlayableView=view };
                var shell=instance.GetComponent<MyFightStatus>();shell.Bind(context,scope);
                view.MyPlayableManager=scope;((IECView)view).Init(new Bridge { GameObject=driver.gameObject,Driver=driver });
                shell.OnStart(true);((IECView)view).Load(data,false);
                // The original playable skips time advancement on its initial
                // Unity frame. Delayed children must cross real frame boundaries.
                int initialFrame=Time.frameCount;
                while(Time.frameCount==initialFrame)yield return null;
                for(int i=0;i<30;i++){scope.Tick(0.02f);scope.LateTick();yield return null;}
                int visible=0;
                if(ExpectVisuals)
                {
                if(started==0)throw new Exception("Current status did not start its original playable");
                var particles=scope.PlayableSlot.GetComponentsInChildren<ParticleSystem>(true);
                if(particles.Length==0)throw new Exception("Native particle hierarchy did not instantiate");
                foreach(var system in particles) system.Simulate(0.4f,false,true,true);
                var renderers=scope.PlayableSlot.GetComponentsInChildren<Renderer>().Where(r=>r.enabled).ToArray();
                if(renderers.Length==0)throw new Exception("No active native status renderers");
                Bounds bounds=renderers[0].bounds;foreach(var renderer in renderers)bounds.Encapsulate(renderer.bounds);
                // Use a complete Editor validation pipeline; the original
                // status materials, shader and particle hierarchy stay intact.
                const string pipelineFolder="Assets/Official/World/Map/13/NativePipeline";
                foreach(string guid in AssetDatabase.FindAssets("t:ScriptableObject",new[]{pipelineFolder}))
                    foreach(var asset in AssetDatabase.LoadAllAssetsAtPath(AssetDatabase.GUIDToAssetPath(guid)))
                        if(asset is ScriptableObject)
                            ResourceReloader.ReloadAllNullIn(asset,"Packages/com.unity.render-pipelines.universal");
                GraphicsSettings.renderPipelineAsset=AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>(
                    pipelineFolder+"/UniversalRenderPipeline.asset");
                var cameraObject=new GameObject("Offscreen camera");var camera=cameraObject.AddComponent<Camera>();
                camera.orthographic=true;camera.orthographicSize=Mathf.Max(bounds.size.x,bounds.size.y)*0.65f+0.2f;
                camera.transform.position=bounds.center-new Vector3(0,0,100);camera.farClipPlane=300;
                camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=Color.black;
                var rt=new RenderTexture(512,512,24);rt.Create();camera.targetTexture=rt;camera.Render();
                RenderTexture.active=rt;var image=new Texture2D(512,512,TextureFormat.RGBA32,false);
                image.ReadPixels(new Rect(0,0,512,512),0,0);image.Apply();
                visible=image.GetPixels32().Count(pixel=>pixel.r>8||pixel.g>8||pixel.b>8);
                File.WriteAllBytes(Path.Combine(work,"current-conqueror.png"),image.EncodeToPNG());
                RenderTexture.active=null;camera.targetTexture=null;rt.Release();
                UnityEngine.Object.Destroy(rt);UnityEngine.Object.Destroy(image);UnityEngine.Object.Destroy(cameraObject);
                if(visible<10)throw new Exception("Current status particle render is empty; particles="+
                    particles.Sum(p=>p.particleCount)+", renderers="+renderers.Length+", bounds="+bounds);
                }
                data.State.SetForbidden(true);scope.Tick(0.1f);scope.LateTick();
                int before=started;data.State.SetForbidden(false);scope.Tick(0.02f);scope.LateTick();
                if(ExpectVisuals&&started<=before)throw new Exception("Unforbid did not restart the current view");
                ((IECView)view).Unload();shell.OnEnd();scope.Tick(0.1f);scope.LateTick();
                if(!ExpectVisuals&&(started!=0||scope.PlayableSlot.GetComponentsInChildren<Renderer>(true).Length!=0))
                    throw new Exception("Original nonvisual status created unexpected presentation");
                File.WriteAllText(Path.Combine(work,"conqueror-result.json"),"{\"passed\":true,\"visiblePixels\":"+visible+",\"startedPlayables\":"+started+"}");
            }
            UnityEngine.Object.DestroyImmediate(host);UnityEngine.Object.DestroyImmediate(unit);
            yield return null;
    }
}
