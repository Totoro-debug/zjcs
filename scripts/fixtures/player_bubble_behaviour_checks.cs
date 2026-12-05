using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEngine;
using Zjcs.Official.PlayerBubbles;
using Zjcs.Official.WorldToUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Offline.World.NativePlayerBubbles;
using Object=UnityEngine.Object;

public static class PlayerBubbleBehaviourChecks
{
    static void Need(bool ok,string message){if(!ok)throw new InvalidOperationException("Current status bubble: "+message);}
    static object Get(object owner,string name)=>owner.GetType().GetField(name,BindingFlags.NonPublic|BindingFlags.Instance).GetValue(owner);
    static void Capture(Camera camera,string state)
    {
        Canvas.ForceUpdateCanvases();camera.Render();var rt=camera.targetTexture;var previous=RenderTexture.active;RenderTexture.active=rt;
        var image=new Texture2D(rt.width,rt.height,TextureFormat.RGB24,false);image.ReadPixels(new Rect(0,0,rt.width,rt.height),0,0);image.Apply();RenderTexture.active=previous;
        File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"player-bubble-behaviour-"+state+".png"),image.EncodeToPNG());
        int pixels=image.GetPixels32().Count(p=>p.r>5||p.g>5||p.b>5);Object.Destroy(image);
        Need(pixels>100,"actual original status skeleton and UI, including dark bubble backgrounds, render on the GPU ("+state+", pixels="+pixels+")");
    }
    sealed class Lease:IPlayerBubblePrefabHandle
    {
        public GameObject Result {get;set;}public bool Disposed;
        public void Dispose(){Disposed=true;}
    }
    sealed class ResourcesPort:IPlayerBubblePrefabLoader
    {
        public readonly List<Lease> Leases=new List<Lease>();public readonly List<string> Paths=new List<string>();
        public IPlayerBubblePrefabHandle LoadPrefab(string path)
        {
            Paths.Add(path);var prefab=Resources.Load<GameObject>("PlayerBubbles/Behaviour/"+path.Substring(path.LastIndexOf('/')+1));
            Need(prefab,"real original status prefab "+path);var lease=new Lease{Result=prefab};Leases.Add(lease);return lease;
        }
    }
    sealed class Followers:IWorldToUIManager
    {
        readonly WorldToUIFollowerBatchUpdater updater;public int Recycled;
        public Followers(WorldToUIFollowerBatchUpdater updater){this.updater=updater;}
        public WorldToUIFollowerBatchUpdater GetLastUpdater()=>updater;
        public void Recycle(WorldToUIFollowerAttachment attachment){Recycled++;attachment.UnbindFollower();}
        public void RegisterUpdater(WorldToUIFollowerBatchUpdater item){}public void UnregisterUpdater(WorldToUIFollowerBatchUpdater item){}
        public void ShowAll(){}public void HideAll(){}
    }
    public static IEnumerator Verify(NativeMap14SharedAssemblies shared)
    {
        var original=Activator.CreateInstance(shared.CommonType("PlayerBehaviourStatusData"));
        NativeMap14SharedPrefabs.Set(original,"Status",Enum.ToObject(shared.CommonType("PlayerBehaviourStatus"),(int)PlayerBehaviourStatus.Battle));
        var data=NativePlayerBubbleBehaviourData.Create(shared,original);Need(ReferenceEquals(data.Original,original)&&data.Status==PlayerBehaviourStatus.Battle,"same original shared status data");
        var cooking=Activator.CreateInstance(shared.CommonType("PlayerEatCookingStatusData"));NativeMap14SharedPrefabs.Set(cooking,"UseItemId",123);
        Need(NativePlayerBubbleBehaviourData.Create(shared,cooking) is IPlayerBubbleEatCookingData eat&&eat.UseItemId==123,"actual original derived cooking data projects the item identity");
        bool rejected=false;try{NativePlayerBubbleBehaviourData.Create(shared,new object());}catch(ArgumentException){rejected=true;}
        Need(rejected,"lookalike status cannot replace actual shared data");
        // The source updater is exercised independently by WorldToUiFollowersChecks.
        // This fixture builds its required ownership objects before showing the real bubble assets.
        var owner=new GameObject("Real original status bubble ownership");owner.SetActive(false);
        var prefab=Resources.Load<GameObject>("PlayerBubbles/Behaviour/PlayerBubbleBehaviour");Need(prefab,"complete original status bubble root");
        var go=Object.Instantiate(prefab,owner.transform,false);var bubble=go.GetComponent<PlayerBubbleBehaviour>();Need(bubble,"original root script binding");
        var resources=new ResourcesPort();
        var followerPrefab=Resources.Load<GameObject>("PlayerBubbles/Behaviour/WorldToUIFollower");Need(followerPrefab,"complete original world-to-UI follower prefab");
        var pool=owner.AddComponent<WorldToUIFollowerPool>();typeof(WorldToUIFollowerPool).GetField("mFollowerPrefab",BindingFlags.NonPublic|BindingFlags.Instance).SetValue(pool,followerPrefab.GetComponent<WorldToUIFollower>());
        var canvasObject=new GameObject("Original status canvas",typeof(RectTransform),typeof(Canvas),typeof(UnityEngine.UI.CanvasScaler));canvasObject.transform.SetParent(owner.transform,false);
        var cameraObject=new GameObject("Original status camera");cameraObject.tag="MainCamera";var camera=cameraObject.AddComponent<Camera>();camera.orthographic=true;camera.orthographicSize=5;camera.transform.position=new Vector3(0,0,-10);
        camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=Color.black;var rt=new RenderTexture(576,1024,24);camera.targetTexture=rt;
        var canvas=canvasObject.GetComponent<Canvas>();canvas.renderMode=RenderMode.ScreenSpaceCamera;canvas.worldCamera=camera;canvas.planeDistance=1;
        canvasObject.GetComponent<UnityEngine.UI.CanvasScaler>().referenceResolution=new Vector2(1080,1920);
        var viewport=new GameObject("Original status viewport",typeof(RectTransform));viewport.transform.SetParent(canvasObject.transform,false);
        var updater=owner.AddComponent<WorldToUIFollowerBatchUpdater>();
        foreach(var pair in new[]{new KeyValuePair<string,object>("mCanvas",canvas),new KeyValuePair<string,object>("mPool",pool),new KeyValuePair<string,object>("mViewPort",viewport.transform)})
            typeof(WorldToUIFollowerBatchUpdater).GetField(pair.Key,BindingFlags.NonPublic|BindingFlags.Instance).SetValue(updater,pair.Value);
        var followers=new Followers(updater);updater.Configure(followers);bubble.Configure(resources,followers);
        var target=new GameObject("Actual status bubble target");bubble.Init(PlayerBubbleType.Behaviour,PlayerBubblePriority.Low,false,target);
        var injectionSlot=new GameObject("Inactive original status injection");injectionSlot.SetActive(false);var sequences=new NativePlayerBubbleSequenceBindings();
        var prior=ProfessionGameObjectPoolBridge.Provider;ProfessionGameObjectPoolBridge.Provider=(scope,source,parent,keep)=>{
            var instance=Object.Instantiate(source,injectionSlot.transform,false);sequences.BindTree(instance);instance.transform.SetParent(parent,keep);return instance;
        };
        owner.SetActive(true);yield return null;Canvas.ForceUpdateCanvases();
        int stops=0;bubble.OnStop+=_=>stops++;
        Need(bubble.Animation.GetClip(bubble.AnimShowName)!=null&&bubble.Animation.GetClip(bubble.AnimHideName)!=null,"both actual original legacy animation clips");
        bubble.SetData(data).Play();yield return new WaitForSeconds(bubble.Animation.GetClip(bubble.AnimShowName).length+.05f);yield return null;
        Need(ReferenceEquals(bubble.BehaviourStatusData,data)&&bubble.Status==PlayerBehaviourStatus.Battle&&bubble.State==PlayerBubbleState.Show&&bubble.Content.gameObject.activeSelf&&bubble.FollowerAttachment.Follower!=null,
            "source stores original data and shows/attaches the actual status prefab");
        Need(resources.Paths.Count==1&&resources.Paths[0]=="UI/Bubble/BehaviourStatusBattle"&&!resources.Leases[0].Disposed,"source path and retained resource handle");
        var alpha=bubble.Animation.GetComponent<CanvasGroup>();Need(alpha&&Mathf.Approximately(alpha.alpha,1),"actual original show clip animates its root CanvasGroup alpha");
        Capture(camera,"Battle");
        bubble.Pause();Need(stops==0&&!bubble.Content.gameObject.activeSelf&&bubble.State==PlayerBubbleState.Show,"nontrigger pause hides content without changing source state or firing completion");
        bubble.Play();Need(resources.Paths.Count==1,"source persistent status cache reuses its original object and handle");
        bubble.Stop();Need(bubble.State==PlayerBubbleState.Hide&&stops==0&&bubble.Animation.IsPlaying(bubble.AnimHideName),"source nontrigger stop starts original hide animation before deferred callback");
        float deadline=Time.realtimeSinceStartup+5;
        while(stops==0&&Time.realtimeSinceStartup<deadline)yield return null;
        Need(stops==1&&!bubble.Content.gameObject.activeSelf&&Mathf.Approximately(alpha.alpha,0),"actual original hide curve reaches zero before the extra-second completion and detach");
        bubble.Init(PlayerBubbleType.Behaviour,PlayerBubblePriority.Low,false,target);bubble.Play();
        bubble.Stop(true);Need(stops==2&&bubble.State==PlayerBubbleState.Hide&&!bubble.Content.gameObject.activeSelf,"instant source stop completes immediately");
        bubble.Init(PlayerBubbleType.Behaviour,PlayerBubblePriority.Low,false,target);bubble.Play();bubble.OnGameObjectPoolReset();
        var cache=(Dictionary<PlayerBehaviourStatus,GameObject>)Get(bubble,"mStatusGoDict");
        Need(cache.Count==1&&!cache[PlayerBehaviourStatus.Battle].activeSelf&&!resources.Leases[0].Disposed,"source pool reset hides cached states while keeping their handles");
        bubble.Stop(true);
        foreach(var status in new[]{PlayerBehaviourStatus.ChangeSkill,PlayerBehaviourStatus.Chat,PlayerBehaviourStatus.Spectating})
        {
            NativeMap14SharedPrefabs.Set(original,"Status",Enum.ToObject(shared.CommonType("PlayerBehaviourStatus"),(int)status));
            bubble.OnGameObjectPoolReset();bubble.Init(PlayerBubbleType.Behaviour,PlayerBubblePriority.Low,false,target);bubble.SetData(data).Play();yield return new WaitForSeconds(bubble.Animation.GetClip(bubble.AnimShowName).length+.05f);yield return null;
            Need(data.Status==status&&cache[status].activeSelf,"same live shared data drives the original "+status+" state");Capture(camera,status.ToString());bubble.Stop(true);
        }
        Need(cache.Count==4&&resources.Paths.Count==4,"each actual native status is cached once with its own retained resource");
        Object.Destroy(owner);yield return null;Need(resources.Leases.TrueForAll(h=>h.Disposed),"source destroy disposes retained status resources");
        sequences.Dispose();ProfessionGameObjectPoolBridge.Provider=prior;Object.Destroy(injectionSlot);Object.Destroy(target);Object.Destroy(cameraObject);Object.Destroy(rt);yield return null;
        Debug.Log("PLAYER_BUBBLE_BEHAVIOUR_CHECKS_PASSED");
    }
}
