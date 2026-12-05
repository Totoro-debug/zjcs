using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.ChatTips;
using Zjcs.Official.PlayerBubbles;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.ProfessionUI;
using Zjcs.Offline.World.NativeChatTips;
using Zjcs.Offline.World.NativePlayerBubbles;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Offline.World.NativeMap14SharedViews;
using Zjcs.Offline.World.NativeMap14ClientComponents;
using SceneType=Zjcs.Official.HomeCamera.SceneType;
using Object=UnityEngine.Object;

public static partial class ChatTipChecks
{
    sealed class ChatScene:IPlayerBubbleSceneData
    {public SceneType SceneType{get;}public ChatScene(SceneType value){SceneType=value;}}
    sealed class ChatScenes:IPlayerBubbleSceneManager
    {
        public IPlayerBubbleSceneData ActiveScene{get;private set;}=new ChatScene(SceneType.Map);
        public event Action<IPlayerBubbleSceneData> OnPreLoadScene;
        public event Action<IPlayerBubbleSceneData,IPlayerBubbleSceneData> OnActiveScenePostUpdate;
        public int Count=>(OnPreLoadScene?.GetInvocationList().Length??0)+(OnActiveScenePostUpdate?.GetInvocationList().Length??0);
        public void Before(SceneType value)=>OnPreLoadScene?.Invoke(new ChatScene(value));
        public void Enter(SceneType value){var before=ActiveScene;ActiveScene=new ChatScene(value);OnActiveScenePostUpdate?.Invoke(before,ActiveScene);}
    }
    static IEnumerator VerifyChatHandlers(MainlineSharedWorld world,IChatContentServices content,NativeChatTipInstantiation instantiation,NativeChatTipAssets native,NativeChatInfo message,GameObject uiOwner)
    {
        var shared=world.Assemblies;using var session=new NativePlayerBubbleChatSession(shared);
        var originalPlayer=shared.Shared.GetType("MeManager",true).GetProperty("MainPlayer").GetValue(null);
        var source=originalPlayer.GetType().GetField("OnReceiveChatMsg").GetValue(originalPlayer);
        void Receive()=>source.GetType().GetMethod("Invoke").Invoke(source,new[]{message.Original});
        int observations=0;IChatInfo observed=null;Action<IChatInfo> observer=value=>{observations++;observed=value;};
        session.MainPlayer.OnReceiveChatMsg+=observer;session.MainPlayer.OnReceiveChatMsg+=observer;Receive();Need(observations==2&&session.SubscriptionCount==2&&ReferenceEquals(((NativeChatInfo)observed).Original,message.Original),"actual shared receive callback preserves duplicate registrations and exact raw message");
        var firstProjection=observed;session.MainPlayer.OnReceiveChatMsg-=observer;Receive();Need(observations==3&&session.SubscriptionCount==1&&ReferenceEquals(firstProjection,observed),"one original GAction subtraction removes one registration; repeated message retains its projection");session.MainPlayer.OnReceiveChatMsg-=observer;Receive();Need(observations==3&&session.SubscriptionCount==0,"source receiver is removed exactly");
        using var data=new NativeMap14SharedViewEntity(shared,world.ClientCharacter);new NativeMap14ClientComponentBindings(shared).Bind(data);
        var owner=new GameObject("Original chat handler ownership");owner.SetActive(false);var entity=owner.AddComponent<MyEntity>();entity.Entity=data;var character=owner.AddComponent<MyCharacter>();character.Bind();var controller=owner.AddComponent<PlayerBubbleController>();
        var handler=owner.AddComponent<PlayerBubbleHandlerChatMap>();var scenes=new ChatScenes();var robot=new NativePlayerBubbleRobotState(shared,character.Component.Original);HandlerField(handler,"mActiveSceneType",SceneType.Map);handler.ChannelTypeList=new List<ChatChannelType>{ChatChannelType.Current};handler.Configure(scenes,robot,new NativePlayerBubbleHandlerSession(shared));handler.ConfigureChat(session,content);
        // A second actual shared grid supplies controlled boundary positions.
        // The handler still traverses the original controller/MyEntity chain.
        var rawEntity=Activator.CreateInstance(shared.CommonType("EcEntity"));var rawGrid=Activator.CreateInstance(shared.CommonType("GridTransformComponent"));rawEntity.GetType().GetMethod("AddComponent",new[]{shared.CommonType("EcComponent")}).Invoke(rawEntity,new[]{rawGrid});
        using var mainData=new NativeMap14SharedViewEntity(shared,rawEntity);var mainOwner=new GameObject("Original chat main-controller grid");var mainEntity=mainOwner.AddComponent<MyEntity>();mainEntity.Entity=mainData;var mapController=new ECWorldMapCharacterView();HandlerField(mapController,"mMyEntity",mainEntity);IMyMapController current=mapController;handler.ConfigureChatMap(new NativePlayerBubbleMapCharacters(()=>current));
        void Position(int dx,int dy){var pos=data.Grid.Pos;NativeMap14SharedPrefabs.Set(rawGrid,"MyPos",Activator.CreateInstance(shared.CommonType("Pos2d"),pos.X+dx,pos.Y+dy));}
        Position(0,0);
        var managerObject=new GameObject("Original chat typed pool");managerObject.transform.SetParent(uiOwner.transform,false);var manager=managerObject.AddComponent<PlayerBubbleManager>();manager.BubbleConfigs=new List<PlayerBubbleManager.BubbleConfig>{new PlayerBubbleManager.BubbleConfig{Type=PlayerBubbleType.Chat,Bubble=native.ChatBubble.GetComponent<PlayerBubbleChat>()}};
        var priorPools=ProfessionGameObjectPoolBridge.Provider;ProfessionGameObjectPoolBridge.Provider=(scope,prefab,parent,keep)=>{var go=priorPools(scope,prefab,parent,keep);if(prefab==native.ChatBubble)go.GetComponent<PlayerBubbleChat>().Configure(instantiation);return go;};
        void Sender(long id)=>NativeMap14SharedPrefabs.Set(message.Original,"Sender",id);
        void Channel(ChatChannelType type)=>NativeMap14SharedPrefabs.Set(message.Original,"ChannelType",Enum.ToObject(shared.CommonType("ChatChannelType"),(int)type));
        PlayerBubbleChat Bubble()=>(PlayerBubbleChat)HandlerGet(handler,"mBubble");
        Channel(ChatChannelType.Current);Sender(731);Receive();Need(Bubble()==null,"inactive source handler rejects receive before entity start");owner.SetActive(true);Need(scenes.Count==2&&session.SubscriptionCount==0,"Awake registers scenes before entity startup");entity.MyStart();Need(session.SubscriptionCount==1&&(bool)HandlerGet(handler,"mActive"),"source entity start subscribes to actual shared player");
        Sender(732);Receive();Need(Bubble()==null,"source sender gate");Sender(731);Channel(ChatChannelType.World);Receive();Need(Bubble()==null,"source configured channel gate");Channel(ChatChannelType.Current);current=null;Receive();Need(Bubble()==null,"original map getter returns null without its main UI controller");current=mapController;
        Position(3,3);Receive();Need(Bubble()==null,"source Manhattan distance six is excluded by authored default five");Position(3,2);
        var detail=((NativeChatInfo.SystemDetail)((IChatContentDataSystem)message.Content).Data).Original;int rule=(int)NativeMap14SharedPrefabs.Get(detail,"SystemRuleId");NativeMap14SharedPrefabs.Set(detail,"SystemRuleId",int.MaxValue);Receive();Need(Bubble()==null,"source missing system rule rejects before creating a bubble");NativeMap14SharedPrefabs.Set(detail,"SystemRuleId",rule);
        Receive();var first=Bubble();Need(first&&first.State==PlayerBubbleState.Show&&first.Priority==PlayerBubblePriority.Medium&&first.Trigger,"exact distance five and actual ChangeSkill rule play an original medium trigger");var tip=(ChatMsgTip)HandlerGet(first,"mMsgTip");Need(ReferenceEquals(((NativeChatInfo)tip.ChatMsg).Original,message.Original),"source handler retains exact shared message through typed manager and native tip");yield return new WaitForSeconds(.15f);
        int stops=0;first.OnStop+=_=>stops++;Receive();Need(stops==1&&Bubble()&&Bubble().State==PlayerBubbleState.Show,"new eligible receive stops and recycles the old bubble before playing its replacement");
        scenes.Before(SceneType.Fight);Need(!(bool)HandlerGet(handler,"mActive")&&Bubble()==null&&session.SubscriptionCount==1,"source scene deactivation instantly clears bubble while receive registration remains until entity removal");Receive();Need(Bubble()==null,"inactive source scene rejects receive");scenes.Enter(SceneType.Map);
        NativeMap14SharedPrefabs.Set(character.Component.Original,"IsRobot",true);Receive();Need(Bubble()==null&&!(bool)HandlerGet(handler,"mActive"),"actual original robot event disables the handler");NativeMap14SharedPrefabs.Set(character.Component.Original,"IsRobot",false);Receive();Need(Bubble(),"source robot exit restores current scene activity");
        tip=(ChatMsgTip)HandlerGet(Bubble(),"mMsgTip");float deadline=Time.realtimeSinceStartup+6;while(Bubble()!=null&&Time.realtimeSinceStartup<deadline)yield return null;Need(Bubble()==null&&!tip.gameObject.activeSelf,"actual native animation close callback stops and recycles the handler bubble");
        Receive();Need(Bubble(),"later receive can borrow the cached original bubble");entity.End(null);entity.Remove(null);Need(session.SubscriptionCount==0&&Bubble()==null&&!(bool)HandlerGet(handler,"mIsInit"),"source removal deactivates before unsubscribing and releases its player identity");Receive();Need(Bubble()==null,"removed source entity receives no message");Object.Destroy(handler);yield return null;Need(scenes.Count==0,"source destruction releases both scene callbacks");
        ProfessionGameObjectPoolBridge.Provider=priorPools;Object.Destroy(owner);Object.Destroy(mainOwner);Object.Destroy(managerObject);yield return null;Need(PlayerBubbleManager.Instace==null,"owned native manager releases its singleton");
        Debug.Log("PLAYER_BUBBLE_CHAT_HANDLERS_CHECKS_PASSED");
    }
}
