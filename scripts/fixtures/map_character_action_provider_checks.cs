using System;
using System.Collections;
using System.Collections.Generic;
using System.Reflection;
using UnityEngine;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.MapCharacterActions;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Offline.World.NativeMap14SharedViews;
using Zjcs.Offline.World.NativeMapCharacterActions;

public static class MapCharacterActionProviderChecks
{
    static bool expectingDuplicate;static int duplicateErrors;
    public static bool IgnoreExpectedLog(string message,LogType type)
    {if(expectingDuplicate&&type==LogType.Error&&message.StartsWith("ECMapCharacterActionProviderView duplicate provider,")){duplicateErrors++;return true;}return false;}
    static void Need(bool value,string reason){if(!value)throw new InvalidOperationException("Original action provider: "+reason);}
    static object Get(object value,string name)=>NativeMap14SharedPrefabs.Get(value,name);
    static void Set(object value,string name,object field)=>NativeMap14SharedPrefabs.Set(value,name,field);
    static int Receivers(object source)
    {for(var type=source.GetType();type!=null;type=type.BaseType){var f=type.GetField("mRecordEventReceivers",BindingFlags.Instance|BindingFlags.NonPublic);if(f!=null)return ((ICollection)f.GetValue(source)).Count;}throw new MissingFieldException("mRecordEventReceivers");}
    public static void Verify(MainlineSharedWorld world,NativeMap14SharedViewEntity data)
    {
        var shared=world.Assemblies;var agent=data.GetComponent<ActionAgentComponentData>();Need(agent!=null,"existing native action agent");
        var container=Get(data.Original,"Container");var entities=(IDictionary)Get(container,"EntityDict");var actions=(IDictionary)Get(agent.Original,"ActionDatas");
        var saved=new List<DictionaryEntry>();foreach(DictionaryEntry pair in actions)saved.Add(pair);actions.Clear();
        var ownedIds=new List<object>();var starts=Get(agent.Original,"StartEvent");var ends=Get(agent.Original,"EndEvent");int startCount=Receivers(starts),endCount=Receivers(ends);
        var facts=new NativeMapCharacterActionProviders(shared);var view=new ECMapCharacterActionProviderView{Facts=facts};int changes=0;IMapCharacterActionProvider last=null;view.OnMapCharacterActionProviderUpdated+=(owner,provider)=>{Need(ReferenceEquals(owner,view),"view event owner identity");changes++;last=provider;};
        object Id(int number)=>Activator.CreateInstance(shared.CommonType("EcEntityIdentifier"),(long)Get(container,"Id"),number);
        object Create(int number,int classId,bool provider,bool action=true)
        {
            var entity=Activator.CreateInstance(shared.CommonType("EcEntity"));var id=Id(number);Need(!entities.Contains(id),"owned test identity is unused");Set(entity,"Id",id);Set(entity,"ClassId",classId);Set(entity,"Container",container);
            // These source objects exercise the client's dispatch contract without
            // starting a synthetic game action or replacing shared action rules.
            var add=entity.GetType().GetMethod("AddComponent",new[]{shared.CommonType("EcComponent")});
            if(action)add.Invoke(entity,new[]{Activator.CreateInstance(shared.CommonType("ActionComponent"))});
            if(provider)add.Invoke(entity,new[]{Activator.CreateInstance(shared.CommonType("ActionMapCharacterActionComponent"))});
            entities.Add(id,entity);ownedIds.Add(id);return entity;
        }
        object Component(object entity,string name)=>entity.GetType().GetMethod("GetComponent",new[]{typeof(Type)}).Invoke(entity,new[]{shared.CommonType(name)});
        void Runtime(object id){var value=Activator.CreateInstance(shared.CommonType("ActionRuntimeData"));Set(value,"EntityId",id);actions.Add(id,value);}
        void Fire(object source,object action)=>source.GetType().GetMethod("FireEvent").Invoke(source,new[]{agent.Original,action});
        void Update(object provider)=>provider.GetType().GetMethod("UpdateFollowPlayerIds").Invoke(provider,new object[]{new List<long>{731,732}});
        try
        {
            var empty=Create(990001,990001,false);var first=Create(990002,990002,true);var second=Create(990003,990003,true);var noAction=Create(990004,990004,false,false);
            var firstAction=Component(first,"ActionComponent");var secondAction=Component(second,"ActionComponent");var firstProvider=Component(first,"IMapCharacterActionDataProvider");var secondProvider=Component(second,"IMapCharacterActionDataProvider");
            Runtime(Id(990099));Runtime(Get(noAction,"Id"));Runtime(Get(empty,"Id"));Runtime(Get(first,"Id"));Runtime(Get(second,"Id"));
            Need(ReferenceEquals(facts.GetEntity(data,Get(first,"Id")),first)&&facts.GetEntity(data,Id(990099))==null,"original container lookup keeps identity and missing entity result");
            Need(ReferenceEquals(facts.GetProvider(firstAction),facts.GetProvider(firstAction))&&ReferenceEquals(facts.GetProvider(firstAction).Original,firstProvider),"same complete native provider is projected once");
            ((IECView)view).Load(data,false);Need(changes==1&&ReferenceEquals(last.Original,firstProvider)&&ReferenceEquals(view.Provider,last),"load skips missing action entities/components and selects the first provider in original dictionary order");
            Need(Receivers(starts)==startCount+1&&Receivers(ends)==endCount+1,"native start and end receiver registration");
            var initial=view.Provider;Update(firstProvider);Need(changes==2&&ReferenceEquals(view.Provider,initial),"actual provider update keeps its object identity");
            Fire(starts,firstAction);Need(changes==3&&ReferenceEquals(last,initial),"repeated start for the same provider notifies without replacing it");Update(firstProvider);Need(changes==4,"same-provider restart does not duplicate data subscription");
            int errorsBefore=duplicateErrors;expectingDuplicate=true;try{Fire(starts,secondAction);}finally{expectingDuplicate=false;}
            Need(duplicateErrors==errorsBefore+1&&changes==4&&ReferenceEquals(view.Provider,initial),"different concurrent provider logs the source error and retains the current one without notifying");
            Fire(ends,secondAction);Need(changes==4&&ReferenceEquals(view.Provider,initial),"unrelated action end leaves the active provider");Fire(ends,firstAction);Need(changes==5&&last==null&&view.Provider==null,"matching end clears before its null-provider event");
            Update(firstProvider);Need(changes==5,"matching end disposes the original provider update lease");
            var previouslyNegative=Create(990005,990001,true);Fire(starts,Component(previouslyNegative,"ActionComponent"));Need(changes==5&&view.Provider==null,"original negative class cache remains authoritative");
            var missingAfterPositive=Create(990006,990002,false);Fire(starts,Component(missingAfterPositive,"ActionComponent"));Need(changes==5&&view.Provider==null,"positive cached class still requires an actual provider component");
            Fire(starts,secondAction);Need(changes==6&&ReferenceEquals(view.Provider.Original,secondProvider),"later start can select another original provider");Update(firstProvider);Need(changes==6,"old provider cannot update its successor");Update(secondProvider);Need(changes==7,"successor native provider dispatches once");
            ((IECView)view).Unload();Need(view.Provider==null&&changes==7&&Receivers(starts)==startCount&&Receivers(ends)==endCount,"source unload clears quietly and removes both native receivers");
            Update(secondProvider);Fire(starts,firstAction);Fire(ends,secondAction);Need(changes==7,"unloaded view receives no native provider or action events");
            ((IECView)view).Load(data,false);Need(changes==8&&ReferenceEquals(view.Provider,initial),"reload re-queries current original actions and reuses exact provider identity");((IECView)view).Unload();Need(Receivers(starts)==startCount&&Receivers(ends)==endCount,"reload releases both original receiver registrations");
            Debug.Log("MAP_CHARACTER_ACTION_PROVIDER_CHECKS_PASSED");
        }
        finally
        {
            expectingDuplicate=false;((IECView)view).Unload();actions.Clear();foreach(var pair in saved)actions.Add(pair.Key,pair.Value);foreach(var id in ownedIds)entities.Remove(id);
        }
    }
}
