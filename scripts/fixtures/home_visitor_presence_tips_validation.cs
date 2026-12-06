using System;
using System.Collections.Generic;
using UnityEditor;
using UnityEngine;
using Zjcs.Official.HomeSceneUiControls;
using Zjcs.Official.HomeVisitorPresenceTips;
using Zjcs.Official.ProfessionUI;

public static class HomeVisitorPresenceTipsValidation
{
    static int checks;
    static void Need(bool value,string message){if(!value)throw new Exception(message);checks++;}
    sealed class Npc:IHomeVisitorPresenceNpc{public NpcType NpcType{get;set;}}
    sealed class Manager:ITipDotNodeManager
    {
        public Action OnAddScopeDataCollector{get;set;}public Action OnRemoveScopeDataCollector{get;set;}
        public readonly HashSet<TipDotConditionNodeBase> Dirty=new HashSet<TipDotConditionNodeBase>();
        public int Removed;
        public TipDotNodeBase FindNodeOrCreate(TipDotNodeKey key)=>throw new Exception("Presence predicate creates no child graph");
        public TipDotNodeBase FindNode(TipDotNodeKey key)=>null;
        public void AddDirtyConditionNode(TipDotConditionNodeBase node)=>Dirty.Add(node);
        public void RemoveDirtyConditionNode(TipDotConditionNodeBase node){Dirty.Remove(node);Removed++;}
    }
    sealed class Services:IHomeVisitorPresenceTipServices
    {
        public Manager Manager;public readonly List<IHomeVisitorPresenceNpc> Npcs=new List<IHomeVisitorPresenceNpc>();
        public IReadOnlyList<IHomeVisitorPresenceNpc> HomeNpcDatas=>Npcs;
        public Action<IHomeVisitorPresenceNpc> Added;public Action Removed;public int AddHooks,RemoveHooks,Unhooks;
        public event Action<IHomeVisitorPresenceNpc> OnPlayerHomeNpcDataAdd{
            add{Need(Manager.OnAddScopeDataCollector!=null,"Base initialization precedes NPC event registration");Added+=value;AddHooks++;}
            remove{Need(Manager.OnAddScopeDataCollector==null&&Manager.Dirty.Count==0,"Base release precedes NPC event removal");Added-=value;Unhooks++;}}
        public event Action OnPlayerHomeNpcDataRemove{add{Removed+=value;RemoveHooks++;}remove{Removed-=value;Unhooks++;}}
    }
    sealed class Definition:ScriptableObject{[SerializeReference]public TipDotNodeBase Node;}
    sealed class BlessingServices:IHomeVisitorBlessingTipServices,IHomeVisitorBlessingTipPlayer,IHomeVisitorTipRelations,IHomeVisitorTipServer,IHomeVisitorTipActivities,IHomeVisitorTipActivityData
    {
        public Manager Manager;public bool Present=true,VisitDisabled,VisitLimited,BlessDisabled,BlessLimited,Legion;public int Friends=1,Hooks,Unhooks;
        public readonly List<string> Calls=new List<string>();public readonly Dictionary<int,long> Amounts=new Dictionary<int,long>{{2,1}};
        public IHomeVisitorBlessingTipPlayer MainPlayer=>Present?this:null;public IHomeVisitorTipServer ServerInfo=>this;public IHomeVisitorTipActivities Activities=>this;public IHomeVisitorTipRelations RelationshipData=>this;
        public VisitorTipActivityType ActivityType{get;set;}=VisitorTipActivityType.ActivityHomeVisit;
        public bool InLegion{get{Calls.Add("legion");return Legion;}}public int FriendCount{get{Calls.Add("friends");return Friends;}}
        public bool IsHomeVisitFuncionLimited(){Calls.Add("visit-limited");return VisitLimited;}public bool IsHomeBlessingFunctionLimited(){Calls.Add("bless-limited");return BlessLimited;}
        public bool CheckFunctionDisabled(IHomeVisitorBlessingTipPlayer player,VisitorTipFunctionType type){Need(player==this,"The original gate queries the actual main-player owner");Calls.Add(type==VisitorTipFunctionType.HomeVisit?"visit-disabled":"bless-disabled");return type==VisitorTipFunctionType.HomeVisit?VisitDisabled:BlessDisabled;}
        public IEnumerable<int> GetAllCardItemIds(){Calls.Add("cards");return new[]{1,2,3};}public long GetItemAmount(int id){Calls.Add("item:"+id);return Amounts.TryGetValue(id,out var count)?count:0;}
        void Hook(){Need(Manager.OnAddScopeDataCollector!=null,"Blessing condition initializes its graph scope before subscribing");Hooks++;}
        void Unhook(){Need(Manager.OnAddScopeDataCollector!=null,"Blessing condition unsubscribes before releasing its graph scope");Unhooks++;}
        Action<object,long,object> items;Action<long,long> legion;Action<object> added;Action<long> removed;Action<VisitorTipFunctionType,bool,object> disabled;Action<VisitorTipActivityType> activity;Action<IHomeVisitorTipActivityData> opened,closed;
        public event Action<object,long,object> OnItemCountUpdate{add{Hook();items+=value;}remove{Unhook();items-=value;}}
        public event Action<long,long> OnLegionUpdate{add{Hook();legion+=value;}remove{Unhook();legion-=value;}}
        public event Action<object> OnAddRelation{add{Hook();added+=value;}remove{Unhook();added-=value;}}
        public event Action<long> OnRemoveRelation{add{Hook();removed+=value;}remove{Unhook();removed-=value;}}
        public event Action<VisitorTipFunctionType,bool,object> OnFunctionDisabledUpdate{add{Hook();disabled+=value;}remove{Unhook();disabled-=value;}}
        public event Action<VisitorTipActivityType> OnActivitiesUpdate{add{Hook();activity+=value;}remove{Unhook();activity-=value;}}
        public event Action<IHomeVisitorTipActivityData> OnActivityOpen{add{Hook();opened+=value;}remove{Unhook();opened-=value;}}
        public event Action<IHomeVisitorTipActivityData> OnActivityClose{add{Hook();closed+=value;}remove{Unhook();closed-=value;}}
        public void Item()=>items?.Invoke(null,0,null);public void Add()=>added?.Invoke(null);public void Remove()=>removed?.Invoke(0);public void LegionChange()=>legion?.Invoke(0,0);
        public void Disabled(VisitorTipFunctionType type)=>disabled?.Invoke(type,false,null);public void Activity(VisitorTipActivityType type)=>activity?.Invoke(type);public void Open()=>opened?.Invoke(this);public void Close()=>closed?.Invoke(this);
        public bool Released=>items==null&&legion==null&&added==null&&removed==null&&disabled==null&&activity==null&&opened==null&&closed==null;
    }
    static void CheckBlessing()
    {
        Need((int)VisitorTipFunctionType.HomeVisit==118&&(int)VisitorTipFunctionType.HomeBless==119&&(int)VisitorTipActivityType.ActivityHomeVisit==38,"Consumed function and activity IDs match the selected original enums");
        var manager=new Manager();var source=new BlessingServices{Manager=manager};var node=new TipDotHomeHasBlessingCardItemConditionNode{Services=source,NodeManager=manager,PresetData=new TipDotNodePresetData()};
        source.Present=false;Need(!node.CheckShowTip()&&source.Calls.Count==0,"Missing main player exits before any feature/card lookup");source.Present=true;
        source.VisitDisabled=true;Need(!node.CheckShowTip()&&string.Join(",",source.Calls)=="visit-disabled","Disabled visiting exits before player limitations or blessing queries");source.VisitDisabled=false;source.Calls.Clear();
        source.VisitLimited=true;Need(!node.CheckShowTip()&&string.Join(",",source.Calls)=="visit-disabled,visit-limited","Limited visiting exits before blessing availability");source.VisitLimited=false;source.Calls.Clear();
        source.BlessDisabled=true;Need(!node.CheckShowTip()&&string.Join(",",source.Calls)=="visit-disabled,visit-limited,bless-disabled","Disabled blessing exits before its player limitation");source.BlessDisabled=false;source.Calls.Clear();
        source.BlessLimited=true;Need(!node.CheckShowTip()&&string.Join(",",source.Calls)=="visit-disabled,visit-limited,bless-disabled,bless-limited","Limited blessing exits before relation and inventory queries");source.BlessLimited=false;source.Calls.Clear();
        source.Friends=0;Need(!node.CheckShowTip()&&!source.Calls.Contains("cards"),"A player with neither friends nor a legion does not enumerate cards");source.Calls.Clear();source.Legion=true;
        Need(node.CheckShowTip()&&string.Join(",",source.Calls)=="visit-disabled,visit-limited,bless-disabled,bless-limited,friends,legion,cards,item:1,item:2","Legion access retains every original short-circuit and ordered card lookup");source.Calls.Clear();source.Friends=1;source.Legion=false;
        Need(node.CheckShowTip()&&!source.Calls.Contains("legion")&&!source.Calls.Contains("item:3"),"Friend access skips the legion lookup and stops on the first positive card amount");source.Amounts.Clear();source.Amounts[1]=-1;source.Calls.Clear();
        Need(!node.CheckShowTip()&&source.Calls.Contains("item:3"),"Zero and negative amounts do not make a blessing card available");source.Amounts[3]=long.MaxValue;Need(node.CheckShowTip(),"Any positive original card amount can enable the tip");
        node.Init();node.IsActive=true;Need(source.Hooks==8,"All eight original dirty-event subscriptions register");
        Action<Action,bool,string> emit=(callback,expected,message)=>{manager.Dirty.Clear();callback();Need(manager.Dirty.Contains(node)==expected,message);};
        emit(source.Item,true,"Inventory changes dirty the blessing condition");emit(source.Add,true,"Relation additions dirty the blessing condition");emit(source.Remove,true,"Relation removals dirty the blessing condition");emit(source.LegionChange,true,"Legion changes dirty the blessing condition");
        emit(()=>source.Disabled((VisitorTipFunctionType)(-1)),false,"Unrelated server feature changes do not dirty the condition");emit(()=>source.Disabled(VisitorTipFunctionType.HomeVisit),true,"Visit availability changes dirty the condition");emit(()=>source.Disabled(VisitorTipFunctionType.HomeBless),true,"Blessing availability changes dirty the condition");
        emit(()=>source.Activity((VisitorTipActivityType)(-1)),false,"Unrelated activity updates are ignored");emit(()=>source.Activity(VisitorTipActivityType.ActivityHomeVisit),true,"Home-visit activity updates dirty the condition");
        source.ActivityType=(VisitorTipActivityType)(-1);emit(source.Open,false,"Unrelated activity opening is ignored");emit(source.Close,false,"Unrelated activity closing is ignored");source.ActivityType=VisitorTipActivityType.ActivityHomeVisit;emit(source.Open,true,"Home-visit activity opening dirties the condition");emit(source.Close,true,"Home-visit activity closing dirties the condition");
        var clone=(TipDotHomeHasBlessingCardItemConditionNode)node.Clone();Need(clone!=node&&clone.Services==source&&clone.NodeManager==null,"Blessing graph clones keep their explicit owner and receive a fresh graph context");
        var definition=ScriptableObject.CreateInstance<Definition>();var restored=ScriptableObject.CreateInstance<Definition>();try{definition.Node=clone;EditorJsonUtility.FromJsonOverwrite(EditorJsonUtility.ToJson(definition),restored);Need(restored.Node is TipDotHomeHasBlessingCardItemConditionNode,"Unity restores the original blessing managed-reference type");}finally{UnityEngine.Object.DestroyImmediate(definition);UnityEngine.Object.DestroyImmediate(restored);}
        node.Release();Need(source.Unhooks==8&&source.Released&&manager.OnAddScopeDataCollector==null&&manager.Dirty.Count==0,"Blessing release removes all event handlers and its common graph state");emit(source.Item,false,"Released inventory events cannot dirty the graph");
    }
    static Npc Data(NpcType type)=>new Npc{NpcType=type};
    public static void Run()
    {
        var manager=new Manager();var services=new Services{Manager=manager};
        var node=new TipDotHomeHasNpcConditionNode{Services=services,NodeManager=manager,PresetData=new TipDotNodePresetData()};
        Need(!node.CheckShowTip(),"Empty original NPC collection hides the visitor tip");
        foreach(NpcType type in Enum.GetValues(typeof(NpcType))){
            services.Npcs.Clear();services.Npcs.Add(Data(type));
            Need(node.CheckShowTip()==(type!=NpcType.AwardRetrieve),"Every original NPC type retains the exact AwardRetrieve exclusion: "+type);
        }
        services.Npcs.Clear();services.Npcs.Add(Data(NpcType.AwardRetrieve));services.Npcs.Add(Data(NpcType.AwardRetrieve));
        Need(!node.CheckShowTip(),"A collection containing only reward retrieval NPCs remains hidden");
        services.Npcs.Add(Data(NpcType.Normal));Need(node.CheckShowTip(),"A qualifying NPC after reward-only entries makes the tip visible");
        node.Init();Need(services.AddHooks==1&&services.RemoveHooks==1,"Both original NPC events register once");
        services.Added(services.Npcs[0]);Need(manager.Dirty.Count==0,"Inactive event dirtiness waits for activation");
        node.IsActive=true;Need(manager.Dirty.Contains(node),"Activation reports the retained dirty state");
        node.UpdateNode();manager.Dirty.Clear();Need(node.IsShowTip&&node.TipDotInfo.TipLevel==ETipDotLevelType.Important,"The shared graph turns the original presence predicate into its important tip state");
        services.Npcs.RemoveAt(2);services.Removed();Need(manager.Dirty.Contains(node),"NPC removal reports the original condition as dirty");
        node.UpdateNode();manager.Dirty.Clear();Need(!node.IsShowTip&&node.TipDotInfo.TipLevel==ETipDotLevelType.None,"Removing the last qualifying NPC clears the shared tip state");
        services.Npcs.Add(Data(NpcType.Story));services.Added(services.Npcs[2]);node.UpdateNode();manager.Dirty.Clear();Need(node.IsShowTip,"NPC addition restores the tip through the common condition update");
        var clone=(TipDotHomeHasNpcConditionNode)node.Clone();Need(clone!=node&&clone.Services==services&&clone.NodeManager==null,"Cloning retains the explicit original data owner and leaves graph ownership to the common factory");
        bool invalid=false;try{clone.Fill((TipDotNodeBase)null);}catch(ArgumentException){invalid=true;}Need(invalid,"Invalid fill input is rejected");
        var definition=ScriptableObject.CreateInstance<Definition>();var restored=ScriptableObject.CreateInstance<Definition>();
        try{definition.Node=clone;EditorJsonUtility.FromJsonOverwrite(EditorJsonUtility.ToJson(definition),restored);Need(restored.Node is TipDotHomeHasNpcConditionNode,"Original graph managed-reference identity survives Unity serialization");Need(((TipDotHomeHasNpcConditionNode)restored.Node).Services==null,"Runtime NPC ownership is injected after serialized graph cloning");}
        finally{UnityEngine.Object.DestroyImmediate(definition);UnityEngine.Object.DestroyImmediate(restored);}
        node.Release();Need(services.Unhooks==2&&manager.Removed==1&&services.Added==null&&services.Removed==null,"Release removes both NPC callbacks and the common dirty-node registration");
        services.Added?.Invoke(Data(NpcType.Normal));services.Removed?.Invoke();Need(manager.Dirty.Count==0,"Released NPC events cannot dirty the destroyed graph owner");
        CheckBlessing();
        Debug.Log("HOME_VISITOR_PRESENCE_TIPS_PASSED: "+checks+" checks; original NPC/card gates, short-circuit order, dirty lifecycle and managed-reference serialization");
    }
}
