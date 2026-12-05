using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using UnityEngine;
using GConfig;
using Zjcs.Official.PlayerBubbles;
using Zjcs.Official.WorldToUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Offline.World.NativeMap14SharedViews;
using Zjcs.Offline.World.NativePlayerBubbles;
using Zjcs.Offline.Cooking;
using Zjcs.Offline.ProfessionUI;
using SceneType=Zjcs.Official.HomeCamera.SceneType;
using Object=UnityEngine.Object;

public static partial class PlayerBubbleBehaviourChecks
{
    sealed class SubscriptionBoundary:IPlayerBubbleLiteStatusInfoManager
    {
        readonly NativePlayerBubbleLocalStatuses real;public Action OnDispose;
        public SubscriptionBoundary(NativePlayerBubbleLocalStatuses real){this.real=real;}
        public IDisposable Subscribe(long id,Action<IPlayerBubbleLiteStatusInfo> callback,bool immediatelyCall=true)=>new Lease(real.Subscribe(id,callback,immediatelyCall),()=>OnDispose?.Invoke());
        sealed class Lease:IDisposable
        {
            IDisposable real;readonly Action observe;
            public Lease(IDisposable real,Action observe){this.real=real;this.observe=observe;}
            public void Dispose(){if(real==null)return;observe();real.Dispose();real=null;}
        }
    }
    sealed class SceneData:IPlayerBubbleSceneData
    {public SceneData(SceneType type){SceneType=type;}public SceneType SceneType{get;}}
    sealed class SceneEvents:IPlayerBubbleSceneManager
    {
        public IPlayerBubbleSceneData ActiveScene{get;private set;}=new SceneData(SceneType.Map);
        public event Action<IPlayerBubbleSceneData> OnPreLoadScene;
        public event Action<IPlayerBubbleSceneData,IPlayerBubbleSceneData> OnActiveScenePostUpdate;
        public int Count=>(OnPreLoadScene?.GetInvocationList().Length??0)+(OnActiveScenePostUpdate?.GetInvocationList().Length??0);
        public void Before(SceneType type)=>OnPreLoadScene?.Invoke(new SceneData(type));
        public void After(SceneType type){var from=ActiveScene;ActiveScene=new SceneData(type);OnActiveScenePostUpdate?.Invoke(from,ActiveScene);}
    }
    sealed class SessionBoundary:IPlayerBubbleHandlerSession
    {
        readonly NativePlayerBubbleHandlerSession real;public bool Playback,ManagerAbsent;
        public SessionBoundary(NativePlayerBubbleHandlerSession real){this.real=real;}
        public bool HasMeManager=>!ManagerAbsent&&real.HasMeManager;
        public bool IsGamePlayback=>Playback||real.IsGamePlayback;
        public IPlayerBubblePlayerContext MainPlayer=>real.MainPlayer;
    }
    static void HandlerField(object owner,string name,object value)
    {
        for(var type=owner.GetType();type!=null;type=type.BaseType)
        {var field=type.GetField(name,BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.DeclaredOnly);if(field!=null){field.SetValue(owner,value);return;}}
        throw new MissingFieldException(name);
    }
    static object HandlerGet(object owner,string name)
    {
        for(var type=owner.GetType();type!=null;type=type.BaseType)
        {var field=type.GetField(name,BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.DeclaredOnly);if(field!=null)return field.GetValue(owner);}
        return NativeMap14SharedPrefabs.Get(owner,name);
    }
    public static IEnumerator VerifyHandlers(MainlineSharedWorld world,NativeMap14SharedViewEntity viewData,object player)
    {
        var shared=world.Assemblies;
        var parsers=shared.Shared.GetType("Parsers",true).GetField("Instance").GetValue(null);
        var configManager=(ConfigManager)HandlerGet(parsers,"mManager");var previousLoader=configManager.FileLoader;var previousFactory=GConfig.FileLoader.sFileLoader;var previousTransform=configManager.PathTransformFunc;
        NativePlayerBubbleStatusConfiguration.Load(shared,configManager);
        Need(ReferenceEquals(configManager.FileLoader,previousLoader)&&ReferenceEquals(GConfig.FileLoader.sFileLoader,previousFactory)&&ReferenceEquals(configManager.PathTransformFunc,previousTransform),"status config load restores the existing shared loader, factory and path binding");
        var rules=new NativePlayerBubbleStatusRules(shared);var realSession=new NativePlayerBubbleHandlerSession(shared);
        Need(realSession.HasMeManager&&realSession.MainPlayer.Id==731,"handler session binds the actual original manager and main player");
        var originals=(IDictionary)HandlerGet(player,"BehaviourStatusDict");Need(originals.Count==0,"isolated source player begins without behaviour statuses");
        var pending=new Queue<Action>();using var statuses=new NativePlayerBubbleLocalStatuses(shared,id=>id==731?player:null,callback=>pending.Enqueue(callback));
        void Flush(){while(pending.Count>0)pending.Dequeue()();}
        void Upsert(object value)=>player.GetType().GetMethod("UpsertBehaviourStatus").Invoke(player,new[]{value});
        void Remove(PlayerBehaviourStatus value)=>player.GetType().GetMethod("RemoveBehaviourStatus").Invoke(player,new[]{Enum.ToObject(shared.CommonType("PlayerBehaviourStatus"),(int)value)});
        object Data(PlayerBehaviourStatus status){var data=Activator.CreateInstance(shared.CommonType("PlayerBehaviourStatusData"));NativeMap14SharedPrefabs.Set(data,"Status",Enum.ToObject(shared.CommonType("PlayerBehaviourStatus"),(int)status));return data;}
        var owner=new GameObject("Original handler owner");owner.SetActive(false);
        var entity=owner.AddComponent<MyEntity>();entity.Entity=viewData;var character=owner.AddComponent<MyCharacter>();character.Bind();
        var originalCharacter=character.Component.Original;var robot=new NativePlayerBubbleRobotState(shared,originalCharacter);
        Need(!robot.IsRobot,"source character is a live nonrobot");bool rejected=false;try{new NativePlayerBubbleRobotState(shared,new object());}catch(ArgumentException){rejected=true;}Need(rejected,"robot facade rejects synthetic lookalikes");
        var controller=owner.AddComponent<PlayerBubbleController>();var handler=owner.AddComponent<PlayerBubbleHandlerBehaviour>();var scenes=new SceneEvents();var session=new SessionBoundary(realSession);
        HandlerField(handler,"mActiveSceneType",SceneType.Map);handler.StatusListenLIst=Enum.GetValues(typeof(PlayerBehaviourStatus)).Cast<PlayerBehaviourStatus>().ToList();handler.Configure(scenes,robot,session);var boundary=new SubscriptionBoundary(statuses);var disposalStates=new List<string>();boundary.OnDispose=()=>disposalStates.Add(HandlerGet(handler,"mActive")+":"+HandlerGet(handler,"mIsInit")+":"+(bool)(MyCharacter)HandlerGet(handler,"mMyCharacter"));handler.ConfigureStatus(boundary,rules);
        var rig=new GameObject("Original handler UI ownership");rig.SetActive(false);
        var prefab=Resources.Load<GameObject>("PlayerBubbles/Behaviour/PlayerBubbleBehaviour");var manager=rig.AddComponent<PlayerBubbleManager>();manager.BubbleConfigs=new List<PlayerBubbleManager.BubbleConfig>{new PlayerBubbleManager.BubbleConfig{Type=PlayerBubbleType.Behaviour,Bubble=prefab.GetComponent<PlayerBubbleBehaviour>()}};
        var pool=rig.AddComponent<WorldToUIFollowerPool>();HandlerField(pool,"mFollowerPrefab",Resources.Load<GameObject>("PlayerBubbles/Behaviour/WorldToUIFollower").GetComponent<WorldToUIFollower>());
        var canvasObject=new GameObject("Original handler canvas",typeof(RectTransform),typeof(Canvas),typeof(UnityEngine.UI.CanvasScaler));canvasObject.transform.SetParent(rig.transform,false);canvasObject.GetComponent<UnityEngine.UI.CanvasScaler>().referenceResolution=new Vector2(1080,1920);
        var cameraObject=new GameObject("Original handler camera");cameraObject.tag="MainCamera";var camera=cameraObject.AddComponent<Camera>();camera.orthographic=true;camera.orthographicSize=5;camera.transform.position=new Vector3(0,0,-10);camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=Color.black;var rt=new RenderTexture(576,1024,24);camera.targetTexture=rt;
        var canvas=canvasObject.GetComponent<Canvas>();canvas.renderMode=RenderMode.ScreenSpaceCamera;canvas.worldCamera=camera;canvas.planeDistance=1;
        var viewport=new GameObject("Original handler viewport",typeof(RectTransform));viewport.transform.SetParent(canvasObject.transform,false);
        var updater=rig.AddComponent<WorldToUIFollowerBatchUpdater>();HandlerField(updater,"mCanvas",canvas);HandlerField(updater,"mPool",pool);HandlerField(updater,"mViewPort",viewport.transform);var followers=new Followers(updater);updater.Configure(followers);
        var resources=new ResourcesPort();var injection=new GameObject("Inactive handler native injection");injection.SetActive(false);using var sequences=new NativePlayerBubbleSequenceBindings();
        using var cooking=new NativePlayerBubbleCookingResources(OfficialCookingCatalog.LoadDefault(),new OfflineProfessionImageResourceLoader(Resources.Load<OfflineProfessionImageCatalog>("PlayerBubbles/Behaviour/CookingIcons")));
        var prior=ProfessionGameObjectPoolBridge.Provider;ProfessionGameObjectPoolBridge.Provider=(scope,source,parent,keep)=>{
            var instance=Object.Instantiate(source,injection.transform,false);sequences.BindTree(instance);
            var bubble=instance.GetComponent<PlayerBubbleBehaviour>();if(bubble)bubble.Configure(resources,followers);
            foreach(var helper in instance.GetComponentsInChildren<PlayerBubbleEatCookingHelper>(true))helper.Configure(cooking);
            instance.transform.SetParent(parent,keep);return instance;
        };
        rig.SetActive(true);owner.SetActive(true);yield return null;Need(scenes.Count==2&&!(bool)HandlerGet(handler,"mIsInit")&&statuses.SubscriptionCount==0,"source Awake only registers entity and scene events");
        entity.MyStart();Need((bool)HandlerGet(handler,"mActive")&&(bool)HandlerGet(handler,"mIsInit")&&(long)HandlerGet(handler,"mPlayerId")==731&&statuses.SubscriptionCount==1,"actual entity start binds identity and subscribes once");Flush();
        var bubbles=(Dictionary<PlayerBehaviourStatus,PlayerBubbleBehaviour>)HandlerGet(handler,"mBubbleDict");Need(bubbles.Count==0,"initial local callback consumes the real empty source status dictionary");
        var observed=new List<IPlayerBubbleLiteStatusInfo>();using var observer=statuses.Subscribe(731,observed.Add,false);
        Need(!rules.Behaviour(PlayerBehaviourStatus.Battle).Trigger,"current original battle status is persistent");var first=Data(PlayerBehaviourStatus.Battle);Upsert(first);
        Need(observed.Count==1&&ReferenceEquals(observed[0].BehaviourStatusDict,observed[0].BehaviourStatusDict),"each source event exposes one stable dictionary snapshot to its subscriber");
        Need(bubbles.Count==1&&ReferenceEquals(((NativePlayerBubbleBehaviourData)bubbles[PlayerBehaviourStatus.Battle].BehaviourStatusData).Original,first),"source upsert drives a native bubble retaining the exact shared status object");
        var battle=bubbles[PlayerBehaviourStatus.Battle];yield return new WaitForSeconds(battle.Animation.GetClip(battle.AnimShowName).length+.05f);Capture(camera,"Handler-Battle");
        Upsert(Data(PlayerBehaviourStatus.Battle));Need(ReferenceEquals(bubbles[PlayerBehaviourStatus.Battle],battle)&&ReferenceEquals(((NativePlayerBubbleBehaviourData)battle.BehaviourStatusData).Original,first),"source set difference ignores changed payload for an already-present status");
        Need(observed.Count==2&&ReferenceEquals(((NativePlayerBubbleBehaviourData)observed[0].BehaviourStatusDict[PlayerBehaviourStatus.Battle]).Original,first)&&!ReferenceEquals(((NativePlayerBubbleBehaviourData)observed[1].BehaviourStatusDict[PlayerBehaviourStatus.Battle]).Original,first),"later source events retain earlier snapshot membership and the exact original value identities");observer.Dispose();
        Remove(PlayerBehaviourStatus.Battle);Need(battle.State==PlayerBubbleState.Hide&&bubbles.Count==1,"source removal starts hide before the deferred recycle callback");
        float until=Time.realtimeSinceStartup+5;while(bubbles.Count>0&&Time.realtimeSinceStartup<until)yield return null;Need(bubbles.Count==0,"source completion recycles and removes its status dictionary entry");
        NativeMap14SharedPrefabs.Set(originalCharacter,"IsRobot",true);Need(!(bool)HandlerGet(handler,"mActive")&&statuses.SubscriptionCount==0,"actual source robot event disables and unsubscribes the handler");Upsert(Data(PlayerBehaviourStatus.Battle));Need(bubbles.Count==0,"inactive source handler receives no local status changes");
        handler.StatusListenLIst.Remove(PlayerBehaviourStatus.Battle);NativeMap14SharedPrefabs.Set(originalCharacter,"IsRobot",false);Flush();Need((bool)HandlerGet(handler,"mActive")&&statuses.SubscriptionCount==1&&bubbles.Count==0,"source configured listen list filters an otherwise valid current status");
        handler.StatusListenLIst.Add(PlayerBehaviourStatus.Battle);Remove(PlayerBehaviourStatus.Battle);Upsert(Data(PlayerBehaviourStatus.Battle));Need(bubbles.Count==1,"later source remove/add publishes the configured status again");
        NativeMap14SharedPrefabs.Set(originalCharacter,"IsRobot",false);Need(statuses.SubscriptionCount==1,"repeated original robot notifications do not duplicate the subscription");
        scenes.Before(SceneType.Fight);Need(!(bool)HandlerGet(handler,"mActive")&&statuses.SubscriptionCount==0&&bubbles.Count==0,"source preload target scene instantly clears active bubbles");scenes.After(SceneType.Map);Flush();Need((bool)HandlerGet(handler,"mActive")&&bubbles.Count==1,"source post-enter event restores the active map subscription");
        session.Playback=true;scenes.Before(SceneType.Map);Need(!(bool)HandlerGet(handler,"mActive")&&statuses.SubscriptionCount==0,"source playback gate disables the handler");session.ManagerAbsent=true;scenes.Before(SceneType.Map);Flush();Need((bool)HandlerGet(handler,"mActive"),"source absent-manager short circuit does not apply the playback flag");session.ManagerAbsent=false;session.Playback=false;
        var calc=typeof(PlayerBubbleHandlerBehaviour).GetMethod("CalcValidStatus",BindingFlags.Instance|BindingFlags.NonPublic);
        Need(((List<PlayerBehaviourStatus>)calc.Invoke(handler,new object[]{null})).Count==0,"source null status dictionary is empty");
        var chat=Activator.CreateInstance(shared.CommonType("PlayerChatStatusData"));NativeMap14SharedPrefabs.Set(chat,"Status",Enum.ToObject(shared.CommonType("PlayerBehaviourStatus"),(int)PlayerBehaviourStatus.Chat));
        var chatData=(IPlayerBubbleChatStatusData)NativePlayerBubbleBehaviourData.Create(shared,chat);
        List<PlayerBehaviourStatus> Valid()=>((List<PlayerBehaviourStatus>)calc.Invoke(handler,new object[]{new Dictionary<PlayerBehaviourStatus,IPlayerBubbleBehaviourData>{{PlayerBehaviourStatus.Chat,chatData}}}));
        NativeMap14SharedPrefabs.Set(chat,"ChannelType",Enum.ToObject(shared.CommonType("ChatChannelType"),(int)ChatChannelType.Private));NativeMap14SharedPrefabs.Set(chat,"ChannelId",731L);
        Need(chatData.IsSameChannel(ChatChannelType.Private,731)&&!chatData.IsSameChannel(ChatChannelType.Private,732),"typed chat facade executes the original same-channel predicate");
        Need(Valid().Contains(PlayerBehaviourStatus.Chat)==rules.ChatChannel(ChatChannelType.Private).ShowBubble,"source private-to-main-player exception respects the actual channel ShowBubble rule");
        NativeMap14SharedPrefabs.Set(chat,"ChannelId",long.MaxValue);Need(!realSession.MainPlayer.ContainChannel(ChatChannelType.Private,long.MaxValue)&&Valid().Count==0,"source foreign private channel is filtered through the original player membership query");
        foreach(var type in Enum.GetValues(typeof(ChatChannelType)).Cast<ChatChannelType>().Where(type=>!rules.ChatChannel(type).ShowBubble))
        {NativeMap14SharedPrefabs.Set(chat,"ChannelType",Enum.ToObject(shared.CommonType("ChatChannelType"),(int)type));Need(Valid().Count==0,"source disabled-channel policy excludes chat status: "+type);}
        entity.End(null);entity.Remove(null);Need(!(bool)HandlerGet(handler,"mActive")&&!(bool)HandlerGet(handler,"mIsInit")&&!(bool)(MyCharacter)HandlerGet(handler,"mMyCharacter")&&(long)HandlerGet(handler,"mPlayerId")==0&&statuses.SubscriptionCount==0&&bubbles.Count==0,"source entity removal clears active bubbles before releasing original identity and robot subscriptions");
        Need(disposalStates.Last()=="False:True:True","source OnActiveChanged runs before removal clears init and character fields");
        Object.Destroy(handler);yield return null;Need(scenes.Count==0,"source OnDestroy unregisters both scene callbacks");
        Remove(PlayerBehaviourStatus.Battle);Flush();Need(originals.Count==0,"isolated source player status dictionary restored");
        ProfessionGameObjectPoolBridge.Provider=prior;Object.Destroy(owner);Object.Destroy(rig);Object.Destroy(injection);Object.Destroy(cameraObject);Object.Destroy(rt);yield return null;
        Need(resources.Leases.All(value=>value.Disposed),"handler native status resources release with their original pooled owners");
        Debug.Log("PLAYER_BUBBLE_HANDLERS_CHECKS_PASSED");
    }
}
