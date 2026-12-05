using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEngine;
using UnityEditor;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Zjcs.Official.PlayerBubbles;
using Zjcs.Official.WorldToUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Offline.World.NativePlayerBubbles;
using Zjcs.Offline.Cooking;
using Zjcs.Offline.ProfessionUI;
using Object=UnityEngine.Object;

public static partial class PlayerBubbleBehaviourChecks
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
    sealed class CookingResources:IPlayerBubbleCookingResources
    {
        readonly NativePlayerBubbleCookingResources real;
        public readonly List<SpriteLease> Leases=new List<SpriteLease>();
        public CookingResources(NativePlayerBubbleCookingResources real){this.real=real;}
        public string ItemIcon(int itemId)=>real.ItemIcon(itemId);
        public IPlayerBubbleSpriteHandle LoadSprite(string path)
        {var lease=new SpriteLease(real.LoadSprite(path));Leases.Add(lease);return lease;}
        public sealed class SpriteLease:IPlayerBubbleSpriteHandle
        {
            readonly IPlayerBubbleSpriteHandle original;public bool Disposed;
            public SpriteLease(IPlayerBubbleSpriteHandle original){this.original=original;}
            public Sprite Result=>original.Result;
            public void Dispose(){original.Dispose();Disposed=true;}
        }
    }
    public static IEnumerator Verify(NativeMap14SharedAssemblies shared)
    {
        var original=Activator.CreateInstance(shared.CommonType("PlayerBehaviourStatusData"));
        NativeMap14SharedPrefabs.Set(original,"Status",Enum.ToObject(shared.CommonType("PlayerBehaviourStatus"),(int)PlayerBehaviourStatus.Battle));
        var data=NativePlayerBubbleBehaviourData.Create(shared,original);Need(ReferenceEquals(data.Original,original)&&data.Status==PlayerBehaviourStatus.Battle,"same original shared status data");
        var cooking=Activator.CreateInstance(shared.CommonType("PlayerEatCookingStatusData"));NativeMap14SharedPrefabs.Set(cooking,"UseItemId",7500);
        NativeMap14SharedPrefabs.Set(cooking,"Status",Enum.ToObject(shared.CommonType("PlayerBehaviourStatus"),(int)PlayerBehaviourStatus.EatCooking));
        var cookingData=NativePlayerBubbleBehaviourData.Create(shared,cooking);
        Need(cookingData is IPlayerBubbleEatCookingData eat&&eat.UseItemId==7500,"actual original derived cooking data projects the item identity");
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
        var cookingCatalog=OfficialCookingCatalog.LoadDefault();var icons=Resources.Load<OfflineProfessionImageCatalog>("PlayerBubbles/Behaviour/CookingIcons");Need(icons,"exact original native food Sprite catalog");
        var cookingReal=new NativePlayerBubbleCookingResources(cookingCatalog,new OfflineProfessionImageResourceLoader(icons));
        foreach(var recipe in cookingCatalog.Recipes)
        {using(var icon=cookingReal.LoadSprite(cookingReal.ItemIcon(recipe.id)))Need(icon.Result,"every current food has its actual native Sprite: "+recipe.id);}
        var cookingResources=new CookingResources(cookingReal);
        var prior=ProfessionGameObjectPoolBridge.Provider;ProfessionGameObjectPoolBridge.Provider=(scope,source,parent,keep)=>{
            var instance=Object.Instantiate(source,injectionSlot.transform,false);sequences.BindTree(instance);
            var originalBubble=instance.GetComponent<PlayerBubbleBehaviour>();if(originalBubble)originalBubble.Configure(resources,followers);
            foreach(var helper in instance.GetComponentsInChildren<PlayerBubbleEatCookingHelper>(true))helper.Configure(cookingResources);
            instance.transform.SetParent(parent,keep);return instance;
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
        var managerObject=new GameObject("Original bubble manager ownership");managerObject.SetActive(false);
        var manager=managerObject.AddComponent<PlayerBubbleManager>();
        manager.BubbleConfigs=new List<PlayerBubbleManager.BubbleConfig>{new PlayerBubbleManager.BubbleConfig{Type=PlayerBubbleType.Behaviour,Bubble=prefab.GetComponent<PlayerBubbleBehaviour>()},new PlayerBubbleManager.BubbleConfig{Type=PlayerBubbleType.Behaviour,Bubble=null}};
        Need(Get(manager,"mPools")==null,"source manager does not create pools before its first borrow");managerObject.SetActive(true);
        Need(PlayerBubbleManager.Instace==manager,"source manager becomes the active singleton on enable");
        var controller=target.AddComponent<PlayerBubbleController>();var rented=manager.GetBubble<PlayerBubbleBehaviour>(PlayerBubbleType.Behaviour);
        Need(rented&&rented!=bubble&&rented.transform.parent==manager.transform&&rented.gameObject.activeInHierarchy,"source first matching config borrows a real active native bubble under its manager");
        NativeMap14SharedPrefabs.Set(original,"Status",Enum.ToObject(shared.CommonType("PlayerBehaviourStatus"),(int)PlayerBehaviourStatus.Battle));
        rented.Init(PlayerBubbleType.Behaviour,PlayerBubblePriority.Low,false,target);rented.SetData(data);
        Action<PlayerBubbleBase> recycle=value=>manager.RecycleBubble(value);rented.OnStop+=recycle;controller.PlayBubble(rented);
        yield return new WaitForSeconds(rented.Animation.GetClip(rented.AnimShowName).length+.05f);Capture(camera,"Manager-Battle");
        Need(ReferenceEquals(Get(controller,"mCurrentBubble"),rented),"real pool rental enters the complete original priority controller");
        controller.StopBubble(rented,true);rented.OnStop-=recycle;
        Need(!rented.gameObject.activeSelf&&Get(controller,"mCurrentBubble")==null,"source completion returns the rental and clears the original controller");
        var rentedAgain=manager.GetBubble<PlayerBubbleBehaviour>(PlayerBubbleType.Behaviour);
        Need(ReferenceEquals(rentedAgain,rented)&&rentedAgain.gameObject.activeSelf,"source pool reuses the exact original instance");
        var rentedCache=(Dictionary<PlayerBehaviourStatus,GameObject>)Get(rentedAgain,"mStatusGoDict");
        Need(rentedCache.Count==1&&!rentedCache[PlayerBehaviourStatus.Battle].activeSelf,"source borrow resets cached native status visibility without discarding cached assets");
        manager.RecycleBubble(rentedAgain);manager.RecycleBubble(null);
        var replacementObject=new GameObject("Second original manager");replacementObject.SetActive(false);var replacement=replacementObject.AddComponent<PlayerBubbleManager>();replacementObject.SetActive(true);
        Need(PlayerBubbleManager.Instace==replacement,"last enabled source manager owns its singleton");managerObject.SetActive(false);
        Need(PlayerBubbleManager.Instace==replacement,"disabling an older manager cannot clear the newer singleton");replacementObject.SetActive(false);Need(PlayerBubbleManager.Instace==null,"disabling the owning manager clears the singleton");
        managerObject.SetActive(true);Need(PlayerBubbleManager.Instace==manager,"re-enabling the source manager binds it again");
        int creates=0,firstKey=0;var typed=new GameObjectTypeSetPools<int,PlayerBubbleBase>(manager.transform,(slot,key,active)=>{creates++;firstKey=key;var instance=ProfessionGameObjectPoolBridge.Instantiate(manager.transform,prefab,slot,false);instance.SetActive(active);return instance;},key=>(key%2).ToString());
        var odd=typed.GetPoolByType(1);Need(ReferenceEquals(odd,typed.GetPoolByType(3))&&creates==0,"source selector shares keys and creates the pool lazily without creating an item");
        var oddItem=odd.Borrow(manager.transform);Need(creates==1&&firstKey==1&&oddItem,"source custom creation retains the key which first created its selected pool");odd.Return(oddItem);typed.Release();yield return null;Need(!oddItem,"source Release destroys pooled objects");
        var explicitSlot=new GameObject("Original per-key pool slot");explicitSlot.transform.SetParent(manager.transform,false);
        var byPrefab=new GameObjectTypeSetPools<int,PlayerBubbleBase>(manager.transform,key=>explicitSlot.transform,key=>prefab);
        var fallbackPool=byPrefab.GetPoolByType(7);var fallbackItem=fallbackPool.Borrow();
        Need(fallbackItem.transform.parent==explicitSlot.transform,"source prefab creation consults its per-key slot only when the requested slot is null");
        fallbackPool.Return(fallbackItem);byPrefab.Release();yield return null;Need(!fallbackItem,"source prefab-path release destroys its returned native instance");
        Object.Destroy(replacementObject);Object.Destroy(managerObject);yield return null;
        Need(PlayerBubbleManager.Instace==null,"source manager owner destruction clears singleton");
        Debug.Log("PLAYER_BUBBLE_MANAGER_CHECKS_PASSED");
        var pipeline=AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>("Assets/Official/World/Map/13/NativePipeline/UniversalRenderPipeline.asset");Need(pipeline,"shared original native render pipeline");
        var post=AssetDatabase.LoadAssetAtPath<PostProcessData>("Assets/Official/World/Map/13/NativePipeline/PostProcessData.asset");ResourceReloader.ReloadAllNullIn(post,"Packages/com.unity.render-pipelines.universal");
        var previousPipeline=GraphicsSettings.defaultRenderPipeline;var previousQuality=QualitySettings.renderPipeline;
        GraphicsSettings.defaultRenderPipeline=pipeline;QualitySettings.renderPipeline=pipeline;cameraObject.AddComponent<UniversalAdditionalCameraData>();
        yield return null;
        bubble.OnGameObjectPoolReset();bubble.Init(PlayerBubbleType.Behaviour,PlayerBubblePriority.Low,true,target);bubble.SetData(cookingData).Play();
        var food=cache[PlayerBehaviourStatus.EatCooking];var effect=food.GetComponentInChildren<EatCookingBehaviourEffect>(true);var helper=effect.EatCookingEffectContent;
        Need(helper.transform.parent==target.transform&&helper.transform.localPosition==effect.PlayerEatEffectLocalPos&&helper.transform.localScale==Vector3.one,"source attaches native food performance to its actual player target");
        Need(helper.CookingIcon.sprite&&helper.CookingIcon.sprite==cookingResources.Leases[0].Result&&cookingResources.Leases.Count==1,"original item config loads its exact Sprite through retained operation");
        Need(!helper.CookingDisappearEffect.activeSelf&&!helper.PlayerEatEffect.activeSelf,"source starts before both timed effects");
        Time.timeScale=0;yield return new WaitForSecondsRealtime(.65f);
        Need(!helper.CookingDisappearEffect.activeSelf&&!helper.PlayerEatEffect.activeSelf,"original food delays use scaled game time");Time.timeScale=1;
        yield return new WaitForSeconds(.2f);
        Capture(camera,"EatCooking-Food");
        yield return new WaitForSeconds(.4f);Need(helper.CookingDisappearEffect.activeSelf&&!helper.PlayerEatEffect.activeSelf,"source first delay enables original disappear effect before eating effect");Capture(camera,"EatCooking-Disappear");
        yield return new WaitForSeconds(.5f);Need(helper.PlayerEatEffect.activeSelf,"source second delay enables original player effect");Capture(camera,"EatCooking-Player");
        int before=stops;deadline=Time.realtimeSinceStartup+6;
        while(stops==before&&Time.realtimeSinceStartup<deadline)yield return null;
        Need(stops==before+1&&!helper.gameObject.activeSelf&&!helper.CookingDisappearEffect.activeSelf&&!helper.PlayerEatEffect.activeSelf,"trigger duration, hide animation and delayed callback deactivate native helper and both effects");
        bubble.OnGameObjectPoolReset();bubble.Init(PlayerBubbleType.Behaviour,PlayerBubblePriority.Low,true,target);bubble.Play();
        Need(cookingResources.Leases.Count==1,"same source cooking ID reuses Sprite operation");before=stops;bubble.Pause();
        Need(stops==before+1&&!helper.gameObject.activeSelf&&bubble.State==PlayerBubbleState.Show,"source trigger pause completes immediately without mutating its show state");
        yield return new WaitForSeconds(1.1f);Need(!helper.CookingDisappearEffect.activeSelf&&!helper.PlayerEatEffect.activeSelf,"disable cancels both pending food coroutines");
        NativeMap14SharedPrefabs.Set(cooking,"UseItemId",7501);bubble.OnGameObjectPoolReset();bubble.Init(PlayerBubbleType.Behaviour,PlayerBubblePriority.Low,true,target);bubble.Play();
        Need(cookingResources.Leases.Count==2&&helper.CookingIcon.sprite==cookingResources.Leases[1].Result&&cookingResources.Leases.All(l=>!l.Disposed),"changed live source item loads new Sprite and retains both source operations");
        before=stops;bubble.Stop(true);Need(stops==before+1&&!helper.gameObject.activeSelf,"instant trigger stop disables food helper immediately");
        Object.Destroy(food);yield return null;
        Object.Destroy(owner);yield return null;yield return null;Need(resources.Leases.TrueForAll(h=>h.Disposed),"source destroy disposes retained status resources");
        sequences.Dispose();ProfessionGameObjectPoolBridge.Provider=prior;Object.Destroy(injectionSlot);Object.Destroy(target);Object.Destroy(cameraObject);Object.Destroy(rt);yield return null;
        cookingReal.Dispose();Need(cookingReal.OpenSpriteHandles==0,"scene resource owner releases every Sprite operation, including source Awake-before-enable ordering");
        GraphicsSettings.defaultRenderPipeline=previousPipeline;QualitySettings.renderPipeline=previousQuality;
        Debug.Log("PLAYER_BUBBLE_BEHAVIOUR_CHECKS_PASSED");
    }
}
