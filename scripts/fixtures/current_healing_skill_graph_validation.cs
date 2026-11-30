using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.BattleSkillPlayables;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.StorySourceFade;
using Zjcs.Official.StoryAnimation;
using Zjcs.Official.World.NativeTerrain.Common;
using Zjcs.Offline.BattleNativePlayables;

// Shared state and the actor/animation host are test boundaries. The actual
// serialized EC view, playable sequence, override clip and particle assets run.
public static class CurrentHealingSkillGraphValidation
{
    private const string Pending="CurrentHealingSkillGraphValidation.Pending";
    private const string Prefix="Combat/SageSummonRestorationSkillGraphs/Prefabs/EcEntity/Fight/FightSkill/12050/";
    private static IEnumerator running;
    private static double deadline;
    [InitializeOnLoadMethod]
    private static void Install()
    {
        EditorApplication.playModeStateChanged+=state=>{
            if(state==PlayModeStateChange.EnteredPlayMode&&SessionState.GetBool(Pending,false))
                EditorApplication.delayCall+=Begin;
        };
        if(EditorApplication.isPlaying&&SessionState.GetBool(Pending,false))EditorApplication.delayCall+=Begin;
    }
    public static void Run()
    {
        string folder="Assets/Validation";
        if(!AssetDatabase.IsValidFolder(folder))AssetDatabase.CreateFolder("Assets","Validation");
        if(!AssetDatabase.LoadAssetAtPath<AnimatorController>(folder+"/Actor.controller"))
        {
            var controller=AnimatorController.CreateAnimatorControllerAtPath(folder+"/Actor.controller");
            controller.AddParameter("skill",AnimatorControllerParameterType.Trigger);
            var clip=new AnimationClip { name="Skill" };AssetDatabase.CreateAsset(clip,folder+"/Skill.anim");
            controller.AddMotion(clip);AssetDatabase.SaveAssets();
        }
        SessionState.SetBool(Pending,true);
        if(EditorApplication.isPlaying)Begin();else EditorApplication.EnterPlaymode();
    }
    private static void Begin()
    {
        if(!SessionState.GetBool(Pending,false))return;SessionState.SetBool(Pending,false);
        File.Delete(Path.Combine(Work,"healing-skill-result.json"));
        running=Steps();deadline=EditorApplication.timeSinceStartup+120;EditorApplication.update+=Advance;
    }
    private static string Work=>Path.GetFullPath(Path.Combine(Application.dataPath,"../.."));
    private static void Advance()
    {
        try
        {
            if(EditorApplication.timeSinceStartup>deadline)throw new TimeoutException("Healing graph fixture timed out");
            if(running.MoveNext())return;
            EditorApplication.update-=Advance;running=null;EditorApplication.Exit(0);
        }
        catch(Exception error)
        {
            EditorApplication.update-=Advance;(running as IDisposable)?.Dispose();running=null;
            Debug.LogException(error);EditorApplication.Exit(1);
        }
    }
    private sealed class Info : FightSkillComponentInfo
    {
        public override bool FlipSource=>false;
        public override bool IsEntityTargetType()=>true;
    }
    private sealed class Skill : FightSkillComponent
    {
        public Data Data;
        private bool interrupted;
        public override EcEntityIdentifier SrcEntityId=>new EcEntityIdentifier(1,1);
        public override EcEntityIdentifier TargetId=>SrcEntityId;
        public override Pos2d TargetPos=>default;
        public override int SkillSlot=>0;
        public override bool Interrupted=>interrupted;
        public override ECViewEntityData Entity=>Data;
        public override FightSkillComponentInfo Info{get;}=new Info();
        public void Interrupt(){interrupted=true;OnInterruped.SafeInvoke(this);}
    }
    private sealed class Data : ECViewEntityData
    {
        public Skill Skill;
        public override int ClassId=>12050;
        public override EcEntityIdentifier Id=>new EcEntityIdentifier(1,2);
        public override T GetComponent<T>()=>Skill is T result?result:default;
    }
    private sealed class Services : IFightSkillViewServices
    {
        public MyEntity Actor;
        public MyEntity GetEntity(EcEntityIdentifier id)=>Actor;
        public Vector3 GridToPos(Pos2d position)=>Vector3.zero;
    }
    private sealed class Bridge : IECViewBridge, IDisposable
    {
        public ECViewDriver Driver;
        public GameObject GameObject=>Driver.gameObject;
        private readonly CancellationTokenSource cancellation=new CancellationTokenSource();
        public IServiceProvider ServiceProvider=>null;
        public CancellationToken DestroyCancellationToken=>cancellation.Token;
        public IClientVisibilitySupporter ClientVisibilitySupporter=>null;
        public IEntityFadeAnimationBridge EntityFadeAnimationBridge=>null;
        public long StartCoroutine(IEnumerator execution)=>throw new InvalidOperationException("Unexpected healing skill coroutine");
        public void StopCoroutine(long id){}
        public T GetView<T>()where T:class,IECView=>Driver.GetView<T>();
        public void Dispose(){cancellation.Cancel();cancellation.Dispose();}
    }
    private static IEnumerator Steps()
    {
        var host=new GameObject("Current healing graph validation");
        var actor=new GameObject("Actor boundary");actor.transform.SetParent(host.transform,false);
        var owner=actor.AddComponent<MyEntity>();
        var animator=actor.AddComponent<Animator>();
        animator.runtimeAnimatorController=AssetDatabase.LoadAssetAtPath<AnimatorController>("Assets/Validation/Actor.controller");
        var animation=actor.AddComponent<AnimationController>();animation.myAnimator=animator;
        animation.CreateOverrideController=true;animation.Init();
        var inactive=new GameObject("Inactive entity injection");inactive.transform.SetParent(host.transform);inactive.SetActive(false);
        GameObject Load(int id)
        {
            var prefab=Resources.Load<GameObject>(Prefix+id);
            if(!prefab)throw new Exception("Missing current healing entity "+id);
            var instance=UnityEngine.Object.Instantiate(prefab,inactive.transform);
            foreach(var node in instance.GetComponentsInChildren<Transform>(true))
                if(GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(node.gameObject)!=0)
                    throw new Exception("Missing script in current healing entity "+id);
            return instance;
        }
        var skillObject=Load(12050);var hitObject=Load(12051);var damageObject=Load(12052);
        var driver=skillObject.GetComponentInChildren<ECViewDriver>(true);
        var view=driver.GetView<ECFightSkillView>();
        var hit=hitObject.GetComponentInChildren<ECViewDriver>(true).GetView<ECFightHitView>();
        var damage=damageObject.GetComponentInChildren<ECViewDriver>(true).GetView<ECFightDamageView>();
        if(view==null||hit==null||damage==null)throw new Exception("Current healing managed view failed to deserialize");
        var refs=new HashSet<GameObject>();view.TryGetPlayables(ref refs);
        if(refs.Count!=1||refs.Single()!=Resources.Load<GameObject>(Prefix+"playable12050"))
            throw new Exception("Current skill view does not resolve its original playable");
        refs.Clear();hit.TryGetPlayables(ref refs);damage.TryGetPlayables(ref refs);
        if(refs.Count!=0||damage.HideDamage||!damage.ShowZeroDamage||!view.ShowSkillReplay)
            throw new Exception("Current healing hit/damage view fields differ");
        var data=new Data();var skill=new Skill { Data=data };data.Skill=skill;
        var entity=skillObject.GetComponent<MyEntity>();entity.Entity=data;
        entity.myContainer=host.AddComponent<CurrentHealingContainer>();
        using(var bridge=new Bridge { Driver=driver })
        using(var scope=new OfflineBattleNativePlayableScope(host.transform,null))
        {
            int started=0;scope.NativePlayableStarted+=(prefab,playable)=>started++;
            view.MyPlayableManager=scope;view.ViewServices=new Services { Actor=owner };
            ((IECView)view).Init(bridge);((IECView)view).Load(data,false);
            int initial=Time.frameCount;while(initial==Time.frameCount)yield return null;
            for(int i=0;i<20;i++){scope.Tick(.02f);scope.LateTick();animator.Update(.02f);yield return null;}
            if(started<4)throw new Exception("Original healing sequence did not start all native leaves");
            var applied=scope.PlayableSlot.GetComponentsInChildren<MyPlayableOverrideAnimator>(true).Single();
            if(!applied.OverrideClip||applied.OverrideClip.length<=0||
                ((AnimatorOverrideController)animation.RuntimeAnimatorController)["Skill"]!=applied.OverrideClip)
                throw new Exception("Current native override clip failed to bind");
            var particles=scope.PlayableSlot.GetComponentsInChildren<ParticleSystem>(true);
            if(particles.Length==0)throw new Exception("Current healing particles are missing");
            foreach(var particle in particles)particle.Simulate(.4f,false,true,true);
            var renderers=scope.PlayableSlot.GetComponentsInChildren<Renderer>().Where(r=>r.enabled).ToArray();
            if(renderers.Length==0)throw new Exception("Current healing renderers are inactive");
            Bounds bounds=renderers[0].bounds;foreach(var renderer in renderers)bounds.Encapsulate(renderer.bounds);
            const string folder="Assets/Official/World/Map/13/NativePipeline";
            foreach(string guid in AssetDatabase.FindAssets("t:ScriptableObject",new[]{folder}))
                foreach(var asset in AssetDatabase.LoadAllAssetsAtPath(AssetDatabase.GUIDToAssetPath(guid)))
                    if(asset is ScriptableObject)ResourceReloader.ReloadAllNullIn(asset,"Packages/com.unity.render-pipelines.universal");
            GraphicsSettings.renderPipelineAsset=AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>(folder+"/UniversalRenderPipeline.asset");
            var cameraObject=new GameObject("Offscreen camera");var camera=cameraObject.AddComponent<Camera>();
            camera.orthographic=true;camera.orthographicSize=Mathf.Max(bounds.size.x,bounds.size.y)*.65f+.2f;
            camera.transform.position=bounds.center-new Vector3(0,0,100);camera.farClipPlane=300;
            camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=Color.black;
            var rt=new RenderTexture(512,512,24);rt.Create();camera.targetTexture=rt;camera.Render();RenderTexture.active=rt;
            var image=new Texture2D(512,512,TextureFormat.RGBA32,false);image.ReadPixels(new Rect(0,0,512,512),0,0);image.Apply();
            int visible=image.GetPixels32().Count(p=>p.r>8||p.g>8||p.b>8);
            File.WriteAllBytes(Path.Combine(Work,"current-healing-skill.png"),image.EncodeToPNG());
            RenderTexture.active=null;camera.targetTexture=null;rt.Release();
            UnityEngine.Object.Destroy(rt);UnityEngine.Object.Destroy(image);UnityEngine.Object.Destroy(cameraObject);
            if(visible<10)throw new Exception("Current healing particle render is empty");
            skill.Interrupt();for(int i=0;i<5;i++){scope.Tick(.02f);scope.LateTick();yield return null;}
            if(scope.PlayableSlot.GetComponentsInChildren<MyPlayable>(true).Any(p=>p.myStatus!=MyPlayable.PlayableStatus.Stop))
                throw new Exception("Interrupted current healing graph did not stop");
            ((IECView)view).Unload();
            File.WriteAllText(Path.Combine(Work,"healing-skill-result.json"),"{\"passed\":true,\"entities\":3,\"startedPlayables\":"+started+",\"visiblePixels\":"+visible+"}");
        }
        UnityEngine.Object.Destroy(host);yield return null;
    }
}

public sealed class CurrentHealingContainer : MyContainer
{
    public override IECViewMapRootLifetime Container=>null;
    public override MyEntity MyRootEntity=>null;
    public override ILogger Logger=>Debug.unityLogger;
}
