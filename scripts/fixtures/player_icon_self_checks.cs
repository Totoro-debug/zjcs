using System;
using System.Collections;
using System.Reflection;
using System.Threading;
using System.Threading.Tasks;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TeamUI;
using Zjcs.Official.WorldUI;
using InfoFixture=Zjcs.Editor.ProfessionUI.ProfessionPlayerInfoValidation;
using Object=UnityEngine.Object;

public static class PlayerIconSelfChecks
{
    static void Need(bool value,string message){if(!value)throw new InvalidOperationException("Current selector/self icon: "+message);}
    static void Set(object owner,string field,object value)=>owner.GetType().GetField(field,BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic).SetValue(owner,value);
    static object Get(object owner,string field)=>owner.GetType().GetField(field,BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic).GetValue(owner);
    public static IEnumerator Verify()
    {
        var ports=new Ports();var root=new GameObject("Current original self/other icon");root.SetActive(false);
        var ui=root.AddComponent<PlayerInfoUI>();ui.mStateSwitcher=WorldStateSwitcher<ActorTargetType>.FromBindings(root,Array.Empty<IWorldStateConfig>());
        Set(ui,"mIsMyselfSwitcher",WorldStateSwitcher<bool>.FromBindings(root,Array.Empty<IWorldStateConfig>()));
        var me=root.AddComponent<PlayerIconMe>();me.InfoUI=ui;
        var other=root.AddComponent<TeamPlayerIconOther>();other.InfoUI=ui;
        var icon=root.AddComponent<TeamPlayerIcon>();icon.myIconMe=me;icon.myIconOther=other;
        Set(icon,"mIsSelfSwitcher",WorldStateSwitcher<bool>.FromBindings(root,Array.Empty<IWorldStateConfig>()));icon.Configure(ports);
        root.SetActive(true);var self=new InfoFixture.Target{Id=1};
        icon.Init(self,skillPlanRef:3,equipPlanRef:4,treasurePlanRef:5,skillPlanGroupId:17);
        Need(icon.InitFinished&&icon.IsSelfPlayer&&me.enabled&&!other.enabled&&ReferenceEquals(icon.TargetData,self),"selector uses source self identity and enables exactly its corresponding child");
        Need((int)Get(me,"mSkillPlanRef")==3&&(int)Get(me,"mEquipPlanRef")==4&&(int)Get(me,"mTreasurePlanRef")==5&&(int)Get(me,"mSkillPlanGroupId")==17,"selector forwards all four original battle-plan refs after initialization");
        Need(Get(me,"mTargetData")==null&&ports.Info.LastTarget==null,"source self Init intentionally leaves its target argument unassigned");
        me.PanelPopupSceneType=7;me.HandleOnClick();var pending=ports.Info.Pending;object brief=ports.Info.PlanBrief;
        Need(ports.Info.PlanBriefBuilds==1&&ports.Info.LastEquipRef==4&&ports.Info.LastTreasureRef==5&&ports.Info.DetailInitializations==0,"self detail constructs the explicit source brief before opening a deferred window");
        me.SetBattlePlanRefs(9,8,7,33);me.PanelPopupSceneType=9;pending(ports.Info);
        Need(ReferenceEquals(ports.Info.LastDetailBrief,brief)&&ports.Info.LastSkill==17&&ports.Info.LastExplicitIndex==2&&ports.Info.LastScene==9,"callback retains clicked brief/group/index while reading the original live scene field");
        me.SetBattlePlanRefs(-1,0,0,-1);me.HandleOnClick();
        Need(ports.Info.BriefBuilds==1&&ports.Info.PlanBriefBuilds==1,"nonpositive refs use the original default brief constructor before popup");
        ports.Info.Pending(ports.Info);Need(ports.Info.LastSkill==123&&ports.Info.LastExplicitIndex==-1,"default self detail passes the duel group and negative explicit-plan sentinel");
        me.SetBattlePlanRefs(1,0,6,0);me.HandleOnClick();ports.Info.Pending(ports.Info);
        Need(ports.Info.PlanBriefBuilds==2&&ports.Info.LastEquipRef==0&&ports.Info.LastTreasureRef==6&&ports.Info.LastExplicitIndex==0&&ports.Info.LastSkill==123,"treasure-only branch and first skill-plan index");
        Need(ports.Info.Player.Subscribers==9,"source self icon attaches all nine player event routes");
        me.enabled=false;Need(!me.InitFinished&&ports.Info.Player.Subscribers==0,"disable releases original player listeners");
        foreach(string field in new[]{"mSkillPlanRef","mEquipPlanRef","mTreasurePlanRef","mSkillPlanGroupId"})Need((int)Get(me,field)==0,"disable clears "+field);
        me.enabled=true;yield return null;
        var external=new InfoFixture.Target{Id=9007199254740993L};icon.Init(external,playerLiteInfo:new object(),skillPlanRef:2,equipPlanRef:3,treasurePlanRef:4,skillPlanGroupId:18);
        Need(!icon.IsSelfPlayer&&!me.enabled&&other.enabled&&icon.InitFinished&&ReferenceEquals(icon.TargetData,external),"selector preserves the full other-player identity and reuses the original other icon");
        Need((int)Get(other,"mSkillPlanRef")==2&&(int)Get(other,"mEquipPlanRef")==3&&(int)Get(other,"mTreasurePlanRef")==4&&(int)Get(other,"mSkillPlanGroupId")==18,"all four other-player plan refs survive the selector branch");
        other.HandleOnClick();Need(ports.Equip==3&&ports.Treasure==4,"selector's other-player refs reach the exact brief request");ports.PendingBrief.SetResult(new object());yield return null;
        Need(ports.Group==18&&ports.Index==1,"selector's other-player skill group and zero-based index reach detail");
        Need(icon.GetPlayerInfoUI()==ui&&icon.GetPlayerInfoData().TargetData==ui.PlayerInfoData.TargetData,"source selector data getters route to the selected child");
        icon.ResetInitState();Need(!me.InitFinished&&!other.InitFinished,"selector resets both source child lifecycles");
        icon.Init(1L);Need(ports.Created==1&&icon.IsSelfPlayer&&me.InitFinished,"long-ID overload uses the real target factory then source self initialization");
        Object.Destroy(root);yield return null;ports.Info.Cleanup();
        Need(ports.Info.Player.Subscribers==0,"destroy releases source self listeners");
        Debug.Log("PLAYER_ICON_SELF_CHECKS_PASSED");
    }
    sealed class Ports:ITeamIconServices,ITeamIconDetailServices
    {
        public readonly InfoFixture.Bindings Info=new InfoFixture.Bindings{DetailDeferred=true};
        public IProfessionPlayerInfoBindings PlayerInfo=>Info;public long MainPlayerId=>1;public bool ManagerAvailable=>true;public bool MainPlayerAvailable=>true;public bool RelationshipAvailable=>true;
        public long Created;public int Equip,Treasure,Group,Index;public TaskCompletionSource<object> PendingBrief;
        public bool IsFriend(long id)=>false;public bool? TeamPlayerOnline(long id)=>true;
        public event Action<long> TeamPlayerOffline,TeamPlayerOnlineChanged,RelationAdded,RelationRemoved;
        public Task<object> GetLiteInfo(IProfessionInfoTarget target,CancellationToken token,bool latest=false)=>Task.FromResult<object>(new object());
        public long LiteInfoId(object info)=>9007199254740993L;public Task WaitForSeconds(float seconds,CancellationToken token)=>throw new NotSupportedException();
        public Task<object> GetPlayerBriefInfo(long id){PendingBrief=new TaskCompletionSource<object>();return PendingBrief.Task;}
        public Task<object> GetPlayerBriefInfo(long id,int equip,int treasure){Equip=equip;Treasure=treasure;return GetPlayerBriefInfo(id);}
        public void PopupNpc(Component owner,IProfessionInfoNpcTarget target)=>throw new NotSupportedException();
        public void PopupPlayer(Component owner,object brief,int scene,int group)=>PopupPlayer(owner,brief,scene,group,-1);
        public void PopupPlayer(Component owner,object brief,int scene,int group,int index){Group=group;Index=index;}
        public IProfessionInfoTarget CreatePlayerTarget(long id){Created=id;return new InfoFixture.Target{Id=id};}
    }
}
