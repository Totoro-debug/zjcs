using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Threading;
using System.Threading.Tasks;
using Cysharp.Threading.Tasks;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TeamUI;
using Zjcs.Official.WorldUI;
using Object=UnityEngine.Object;

public sealed class PlayerIconStatusBoundary:MonoBehaviour,ITeamIconStatus
{
    public bool InitFinished{get;set;}=true;
    public bool IsVisible{get;set;}=true;
    public int Initializations,FriendUpdates,FriendFlags;
    public void Init(IProfessionInfoTarget target){Initializations++;}
    public void UpdateFriendshipStatus(){FriendUpdates++;}
    public void SetFriendInfo(bool show){FriendFlags++;}
}
public static class PlayerIconOtherChecks
{
    static void Need(bool value,string message){if(!value)throw new InvalidOperationException("Current PlayerIconOther: "+message);}
    static void Set(object owner,string field,object value)=>owner.GetType().GetField(field,BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic).SetValue(owner,value);
    static object Get(object owner,string field)=>owner.GetType().GetField(field,BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic).GetValue(owner);
    public static IEnumerator Verify()
    {
        var graph=new Ports();var root=new GameObject("Original icon lifecycle boundary");root.SetActive(false);
        var ui=root.AddComponent<PlayerInfoUI>();ui.mStateSwitcher=WorldStateSwitcher<ActorTargetType>.FromBindings(root,Array.Empty<IWorldStateConfig>());
        Set(ui,"mIsMyselfSwitcher",WorldStateSwitcher<bool>.FromBindings(root,Array.Empty<IWorldStateConfig>()));
        var icon=root.AddComponent<TeamPlayerIconOther>();icon.InfoUI=ui;icon.Configure(graph);
        int callbacks=0;var target=new Target{Id=9007199254740993L};
        icon.Init(target,playerLiteInfo:new Lite{Id=target.Id},onLiteInfoUpdated:_=>callbacks++);
        Need(!icon.InitFinished&&graph.Requests.Count==0,"inactive initialization defers data refresh");
        root.SetActive(true);yield return null;
        Need(icon.InitFinished&&callbacks==1&&ReferenceEquals(icon.mInfoData.TargetData,target),"prebound source data and exact 64-bit target identity");
        icon.SetBattlePlanRefs(3,4,5,17);icon.HandleOnClick();
        Need(graph.BriefArguments==(target.Id,4,5)&&graph.Popups.Count==0,"original explicit equipment and treasure refs precede await");
        var brief=new object();graph.Brief.SetResult(brief);yield return null;
        Need(graph.Popups.Single()==(brief,4,17,2),"popup retains scene, explicit group and zero-based skill plan");
        icon.SetBattlePlanRefs(0,0,0,0);icon.HandleOnClick();graph.Brief.SetResult(brief);yield return null;
        Need(graph.PlainBriefRequests==1&&graph.Popups.Last()==(brief,4,123,-1)&&graph.DuelQueries==1,"default brief branch and original duel group fallback");
        icon.SetBattlePlanRefs(-1,-2,-3,-4);icon.HandleOnClick();graph.Brief.SetResult(brief);yield return null;
        Need(graph.PlainBriefRequests==2&&graph.Popups.Last()==(brief,4,123,-1),"nonpositive refs retain the original default branches");
        icon.HandleOnClick();var pending=graph.Brief;root.SetActive(false);pending.SetResult(brief);yield return null;
        Need(graph.Popups.Count==3&&!icon.InitFinished,"inactive game object prevents an awaited popup");
        foreach(string field in new[]{"mSkillPlanRef","mEquipPlanRef","mTreasurePlanRef","mSkillPlanGroupId"})Need((int)Get(icon,field)==0,"disable clears "+field);
        root.SetActive(true);yield return null;icon.SetBattlePlanRefs(5,0,0,27);icon.HandleOnClick();pending=graph.Brief;
        icon.enabled=false;pending.SetResult(brief);yield return null;
        Need(graph.Popups.Count==4&&graph.Popups.Last()==(brief,4,123,-1),"source checks game-object activity after await and reads cleared refs even when the component is disabled");
        icon.enabled=true;yield return null;
        var status=root.AddComponent<PlayerIconStatusBoundary>();icon.myIconStatus=status;
        icon.Init(target,forceShowStatus:false,playerLiteInfo:new Lite{Id=target.Id});
        Need(!status.enabled&&status.Initializations==1&&status.FriendUpdates==2&&graph.RelationSubscribers==2,"original initial and enable status refresh plus relation subscriptions");
        status.InitFinished=false;Need(!icon.InitFinished,"visible status delays initialization completion");
        status.IsVisible=false;Need(icon.InitFinished,"hidden status does not block completion");status.IsVisible=true;status.InitFinished=true;
        int updates=status.FriendFlags;graph.EmitAdded(target.Id+1);graph.EmitRemoved(target.Id+1);Need(status.FriendFlags==updates,"unrelated relation events do not refresh");
        graph.Friend=true;graph.EmitAdded(target.Id);Need(status.enabled,"matching relation enables original friendship status");
        graph.Friend=false;graph.EmitRemoved(target.Id);Need(!status.enabled,"matching removal restores original nonfriend status");
        root.SetActive(false);Need(graph.RelationSubscribers==0,"disable releases both original relation listeners");
        icon.myIconStatus=null;
        icon.Init(target,keepUpdate:true,onLiteInfoUpdated:_=>callbacks++);graph.NextLite=new TaskCompletionSource<object>();root.SetActive(true);
        Need(!icon.InitFinished&&graph.Requests.Last().latest==false,"first request awaits actual source data");
        graph.NextLite.SetResult(new Lite{Id=target.Id});graph.NextLite=null;yield return null;
        Need(icon.InitFinished,"first asynchronous result initializes");
        int requests=graph.Requests.Count;float timeScale=Time.timeScale;
        Time.timeScale=0;yield return null;yield return null;Need(graph.Requests.Count==requests,"original nine-second delay uses scaled game time");
        Time.timeScale=100;float before=Time.time,deadline=Time.realtimeSinceStartup+5;
        while(graph.Requests.Count==requests&&Time.realtimeSinceStartup<deadline)yield return null;
        Time.timeScale=timeScale;
        Need(graph.Requests.Count==requests+1&&graph.Requests.Last().latest&&Time.time-before>=8.9f,"original LastPostLateUpdate delay requests latest data only after nine game seconds");
        var token=graph.Requests.Last().token;root.SetActive(false);yield return null;
        Need(token.IsCancellationRequested&&Get(icon,"mCancellationTokenDisposable")==null,"loop cancellation disposes and clears its source owner");
        graph.NextLite=new TaskCompletionSource<object>();icon.Init(target,keepUpdate:true,onLiteInfoUpdated:_=>callbacks++);root.SetActive(true);
        var late=graph.NextLite;token=graph.Requests.Last().token;root.SetActive(false);int previous=callbacks;
        late.SetResult(new Lite{Id=target.Id});graph.NextLite=null;yield return null;
        Need(token.IsCancellationRequested&&callbacks==previous+1&&icon.InitFinished,"original pending-result callback is retained after disable; no invented active guard");
        var npc=new Target{Id=55,Npc=true};icon.Init(npc,playerLiteInfo:new Lite{Id=55});root.SetActive(true);yield return null;
        icon.HandleOnClick();Need(graph.NpcPopups==1,"original NPC popup branch");icon.IsShowNpcInfo=false;icon.HandleOnClick();Need(graph.NpcPopups==1,"NPC popup visibility guard");
        root.SetActive(false);icon.Init(target.Id,playerLiteInfo:new Lite{Id=target.Id});root.SetActive(true);yield return null;
        Need(graph.CreatedTarget==target.Id&&icon.InitFinished,"player-id overload uses the actual target factory");
        Object.Destroy(root);yield return null;
        Debug.Log("PLAYER_ICON_OTHER_CHECKS_PASSED");
    }
    sealed class Target:IProfessionInfoNpcTarget
    {
        public long Id;public bool Npc;
        public ActorTargetType TargetType=>Npc?ActorTargetType.Npc:ActorTargetType.Player;
        public long TargetId=>Id;public long ServerId=>-1;public bool IsNpc=>Npc;public int NpcClassId=>55;
        public string GetFigurePath(Sex sex)=>null;public bool CheckActorCanAssist(int type)=>true;
    }
    sealed class Lite{public long Id;}
    sealed class Ports:ITeamIconServices,ITeamIconDetailServices,IProfessionPlayerInfoBindings
    {
        public bool Friend;public long CreatedTarget;public int PlainBriefRequests,NpcPopups,DuelQueries;
        public readonly List<(long id,bool latest,CancellationToken token)> Requests=new List<(long,bool,CancellationToken)>();
        public readonly List<(object info,int scene,int group,int index)> Popups=new List<(object,int,int,int)>();
        public TaskCompletionSource<object> NextLite,Brief;public (long id,int equip,int treasure) BriefArguments;
        public IProfessionPlayerInfoBindings PlayerInfo=>this;public long MainPlayerId=>1;public bool ManagerAvailable=>true;public bool MainPlayerAvailable=>true;public bool RelationshipAvailable=>true;
        public bool IsFriend(long id)=>Friend;public bool? TeamPlayerOnline(long id)=>true;
        public event Action<long> TeamPlayerOffline,TeamPlayerOnlineChanged,RelationAdded,RelationRemoved;
        public int RelationSubscribers=>(RelationAdded?.GetInvocationList().Length??0)+(RelationRemoved?.GetInvocationList().Length??0);
        public void EmitAdded(long id)=>RelationAdded?.Invoke(id);public void EmitRemoved(long id)=>RelationRemoved?.Invoke(id);
        public Task<object> GetLiteInfo(IProfessionInfoTarget target,CancellationToken token,bool latest=false)
        {Requests.Add((target.TargetId,latest,token));return NextLite?.Task??Task.FromResult<object>(new Lite{Id=target.TargetId});}
        public long LiteInfoId(object value)=>((Lite)value).Id;
        public Task WaitForSeconds(float seconds,CancellationToken token)=>throw new InvalidOperationException("Use the original UniTask player-loop delay");
        public Task<object> GetPlayerBriefInfo(long id){PlainBriefRequests++;Brief=new TaskCompletionSource<object>();return Brief.Task;}
        public Task<object> GetPlayerBriefInfo(long id,int equip,int treasure){BriefArguments=(id,equip,treasure);Brief=new TaskCompletionSource<object>();return Brief.Task;}
        public void PopupNpc(Component owner,IProfessionInfoNpcTarget target){NpcPopups++;}
        public void PopupPlayer(Component owner,object info,int scene,int group)=>PopupPlayer(owner,info,scene,group,-1);
        public void PopupPlayer(Component owner,object info,int scene,int group,int index){Popups.Add((info,scene,group,index));}
        public IProfessionInfoTarget CreatePlayerTarget(long id){CreatedTarget=id;return new Target{Id=id};}
        public IProfessionInfoPlayer MainPlayer=>null;public SafeAction OnPlayerUpdate=>throw new NotSupportedException();
        public IProfessionImageResourceLoader Resources=>throw new NotSupportedException();
        public PlayerInfoData BuildLiteData(object value,IProfessionInfoTarget target)=>new PlayerInfoData{TargetData=target,Name="Source",Sex=Sex.Male};
        public PlayerInfoData BuildData(IProfessionInfoPlayer player)=>throw new NotSupportedException();public object BuildBriefInfo(IProfessionInfoPlayer player,bool online)=>throw new NotSupportedException();
        public object CreateNameArg(string name,bool translate)=>name;public object CompactNumber(long value)=>value;public string SubRankKey(int rank)=>"rank";public string ProfessionNameKey(int profession)=>"profession";
        public string GetFullBodyGuid(int profession,Sex sex)=>throw new NotSupportedException();public string FirstProfessionIcon(int profession)=>throw new NotSupportedException();public string ThirdProfessionIcon(int profession)=>throw new NotSupportedException();
        public ProfessionInfoText NameWithPlanes(object arg,long server)=>new ProfessionInfoText("name");public bool HasHonorTitle(object appearance)=>false;
        public ProfessionInfoNpcDefinition GetNpc(int id)=>throw new NotSupportedException();public GameObject InstantiateKeepScale(GameObject prefab,Transform parent)=>throw new NotSupportedException();public void OverrideNpcInitialAnimation(GameObject model,int id)=>throw new NotSupportedException();
        public TeamTargetCatalog? TeamCatalog(Component component)=>null;public ProfessionInfoRobotInvite RobotInvite(Component component)=>null;public ProfessionInfoRobotInvite DefaultRobotInvite()=>throw new NotSupportedException();
        public bool CanJointTogether(int a,int b)=>false;public int DuelSkillGroup(long a,long b){Need(a==-1&&b==-1,"original duel group query identity");DuelQueries++;return 123;}
        public void Popup(Component owner,Action<IProfessionPlayerInfoDetailPanel> initialized)=>throw new NotSupportedException();
    }
}
