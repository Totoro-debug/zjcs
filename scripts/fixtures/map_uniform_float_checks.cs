using System;
using System.Collections;
using System.Collections.Generic;
using System.Reflection;
using System.Threading;
using UnityEngine;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityViews;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.MapUniformFloat;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.StorySourceFade;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Offline.World.NativeMap14SharedViews;
using Zjcs.Offline.World.NativeMapUniformFloat;
using Object=UnityEngine.Object;

public sealed class MapUniformFloatPetProbe:MonoBehaviour { public Transform Slot; }
public static class MapUniformFloatChecks
{
    static void Need(bool value,string reason) { if(!value)throw new InvalidOperationException("Original uniform float: "+reason); }
    static void Field(object owner,string name,object value)=>owner.GetType().GetField(name,BindingFlags.Instance|BindingFlags.NonPublic).SetValue(owner,value);
    static int Entries(ECCharacterUniformFloatMovementTargetView view)=>((IDictionary)view.GetType().GetField("mTransAndDefaultLocalPosDict",BindingFlags.Instance|BindingFlags.NonPublic).GetValue(view)).Count;
    static void Position(Transform slot,Vector3 expected,string message)=>Need(Vector3.Distance(slot.localPosition,expected)<.0001f,message);
    public static IEnumerator Verify(MainlineSharedWorld world,ECMapCharacterBaseView controller)
    {
        var data=(NativeMap14SharedViewEntity)controller.MyEntity.Entity;
        var bindings=new NativeMapUniformFloatBindings(world.Assemblies);bindings.Bind(data);
        var character=data.GetComponent<UniformFloatCharacterData>();bindings.Bind(data);
        Need(ReferenceEquals(character,data.GetComponent<UniformFloatCharacterData>())&&character.PlayerId==731,"same live original character projection on repeated binding");
        var source=world.ClientCharacter.GetType().GetMethod("GetComponent",new[]{typeof(Type)}).Invoke(world.ClientCharacter,new[]{world.Assemblies.CommonType("CharacterComponent")});
        Need(ReferenceEquals(character.ComponentInfo,NativeMap14SharedPrefabs.Get(source,"_Info")),"original component info identity");
        var owner=new GameObject("Isolated uniform float target");owner.SetActive(false);owner.AddComponent<MyEntity>().Entity=data;
        owner.AddComponent<WorldPlayerInputControllerEndpoint>().View=controller;
        var slotA=new GameObject("Original configured slot A").transform;slotA.SetParent(owner.transform,false);var a=new Vector3(1,2,3);slotA.localPosition=a;
        var slotB=new GameObject("Original configured slot B").transform;slotB.SetParent(owner.transform,false);var b=new Vector3(-4,5,6);slotB.localPosition=b;
        var petA=new GameObject("Isolated borrowed pet A").AddComponent<MapUniformFloatPetProbe>();petA.Slot=new GameObject("Actual pet A slot").transform;var pa=new Vector3(2,3,4);petA.Slot.localPosition=pa;
        var petB=new GameObject("Isolated borrowed pet B").AddComponent<MapUniformFloatPetProbe>();petB.Slot=new GameObject("Actual pet B slot").transform;var pb=new Vector3(5,6,7);petB.Slot.localPosition=pb;
        var petNoSlot=new GameObject("Isolated borrowed pet without slot").AddComponent<MapUniformFloatPetProbe>();
        var pets=new Pets();pets.Current=new UniformFloatPetReference(petA,()=>petA.Slot);var updates=new Updates();
        var view=new ECCharacterUniformFloatMovementTargetView{MapPetManager=pets,MapPetManagerPetUpdateSubscriber=updates};
        Field(view,"mFollowMoveSlots",new List<Transform>{slotA,slotB});((IECView)view).Init(new Bridge(owner,view));
        pets.OnQuery=()=>Need(updates.Count==0,"initial pet lookup precedes subscription");
        Need(view.EntityEnted,"unloaded source target defaults to ended");((IECView)view).Load(data,false);pets.OnQuery=null;
        Need(!view.EntityEnted&&Entries(view)==3&&updates.Count==1&&pets.Player==731,"load caches configured slots, real player identity and actual pet slot");
        var driverObject=new GameObject("Inactive original view driver");driverObject.transform.SetParent(owner.transform,false);driverObject.SetActive(false);
        var driver=driverObject.AddComponent<ECViewDriver>();Field(driver,"mECViews",new List<IECView>{view});
        var support=owner.AddComponent<MapCharacterUniformFloatMovementTargetSupport>();Field(support,"mECViewDriver",driver);
        Need(support.EntityEnted,"support defaults to ended until Start resolves the managed view");support.FollowMove(Vector3.one);Position(slotA,a,"unresolved support does not move slots");
        owner.SetActive(true);yield return null;Need(!support.EntityEnted,"Start gets the actual managed view through its serialized ECViewDriver");
        var offset=new Vector3(10,-20,30);support.FollowMove(offset);Position(slotA,a+offset*.3f,"first original 0.3 interpolation");Position(slotB,b+offset*.3f,"all configured slots interpolate");Position(petA.Slot,pa+offset*.3f,"actual borrowed pet slot interpolates");
        support.FollowMove(offset);Position(slotA,a+offset*.51f,"second move uses current position and cached default");Position(petA.Slot,pa+offset*.51f,"pet shares the same source interpolation");support.StopFollow();Position(slotA,a,"stop restores configured default");Position(petA.Slot,pa,"stop restores pet default");
        int queried=pets.Queries;updates.Publish(732);Need(pets.Queries==queried,"other-player notification is ignored");
        pets.Current=new UniformFloatPetReference(petA,()=>petA.Slot);updates.Publish(731);Need(Entries(view)==3,"same Unity pet identity does not add a duplicate slot");
        support.FollowMove(offset);pets.Current=new UniformFloatPetReference(petB,()=>petB.Slot);updates.Publish(731);
        Position(petA.Slot,pa,"pet replacement restores old slot immediately");Need(Entries(view)==3,"pet replacement removes old cache entry");
        support.FollowMove(offset);Position(petB.Slot,pb+offset*.3f,"replacement pet gets its own original local position");
        pets.Current=new UniformFloatPetReference(petNoSlot,()=>petNoSlot.Slot);updates.Publish(731);Position(petB.Slot,pb,"missing new pet slot restores previous pet");Need(Entries(view)==2,"missing pet slot is not cached");
        pets.Current=new UniformFloatPetReference(petB,()=>petB.Slot);updates.Publish(731);support.FollowMove(offset);
        updates.OnDispose=()=>{Need(view.EntityEnted,"unload clears entity before disposing subscription");Need(slotA.localPosition!=a&&petB.Slot.localPosition!=pb,"subscription disposes before restoring slots");};
        ((IECView)view).Unload();Need(updates.Count==0&&updates.Disposals==1&&Entries(view)==0&&view.EntityEnted,"unload releases its lease and clears cached positions");
        Position(slotA,a,"unload restores configured slot A");Position(slotB,b,"unload restores configured slot B");Position(petB.Slot,pb,"unload restores borrowed pet slot");updates.OnDispose=null;
        ((IECView)view).Load(data,false);Need(Entries(view)==2&&updates.Count==1,"source retains pet identity across unload and does not re-add the same pet on reload");
        support.FollowMove(offset);Position(petB.Slot,pb,"retained same-pet reload follows original source cache behavior");((IECView)view).Unload();Need(updates.Count==0&&updates.Disposals==2,"reload owns a fresh subscription lease");
        Field(view,"mFollowMoveSlots",new List<Transform>());pets.Current=new UniformFloatPetReference(petA,()=>petA.Slot);((IECView)view).Load(data,false);Need(Entries(view)==1,"empty configured slots still cache the new pet on load");
        support.FollowMove(offset);Position(petA.Slot,pa,"empty configured list returns before pet interpolation");petA.Slot.localPosition=pa+Vector3.one;support.StopFollow();Position(petA.Slot,pa+Vector3.one,"empty configured list also gates stop");((IECView)view).Unload();Position(petA.Slot,pa,"unload still restores cached pet with an empty configured list");
        Field(view,"mFollowMoveSlots",new List<Transform>{slotA});int before=pets.Queries;((IECView)view).Load(new EmptyEntity(),false);Need(view.EntityEnted&&updates.Count==0&&pets.Queries==before,"absent character keeps ended state and never queries/subscribes to pets");support.FollowMove(offset);Position(slotA,a+offset*.3f,"source movement retains its configured-slot behavior without a character");((IECView)view).Unload();Position(slotA,a,"no-character unload restores positions");
        ((IECView)view).Load(data,false);NativeMap14SharedPrefabs.Set(world.ClientCharacter,"Ended",true);Need(support.EntityEnted,"ended state reads the same original entity");NativeMap14SharedPrefabs.Set(world.ClientCharacter,"Ended",false);Need(!support.EntityEnted,"live original entity state remains visible");((IECView)view).Unload();
        Object.Destroy(owner);Object.Destroy(petA.Slot.gameObject);Object.Destroy(petB.Slot.gameObject);Object.Destroy(petA.gameObject);Object.Destroy(petB.gameObject);Object.Destroy(petNoSlot.gameObject);yield return null;
        Debug.Log("MAP_UNIFORM_FLOAT_CHECKS_PASSED");
    }
    sealed class Pets:IMapPetManager
    {
        public IUniformFloatPet Current;public long Player;public int Queries;public Action OnQuery;
        public bool TryGetPet(long id,out IUniformFloatPet pet){Player=id;Queries++;OnQuery?.Invoke();pet=Current;return pet!=null;}
    }
    sealed class Updates:IUniformFloatPetUpdates
    {
        Action<MapPetManagerPetUpdateInfo> handlers;public int Count,Disposals;public Action OnDispose;
        public IDisposable Subscribe(Action<MapPetManagerPetUpdateInfo> callback){handlers+=callback;Count++;return new Lease(this,callback);}
        public void Publish(long id)=>handlers?.Invoke(new MapPetManagerPetUpdateInfo{PlayerId=id});
        sealed class Lease:IDisposable
        {
            Updates owner;readonly Action<MapPetManagerPetUpdateInfo> callback;public Lease(Updates owner,Action<MapPetManagerPetUpdateInfo> callback){this.owner=owner;this.callback=callback;}
            public void Dispose(){if(owner==null)return;owner.OnDispose?.Invoke();owner.handlers-=callback;owner.Count--;owner.Disposals++;owner=null;}
        }
    }
    sealed class EmptyEntity:ECViewEntityData
    { public override int ClassId=>0;public override EcEntityIdentifier Id=>default;public override T GetComponent<T>()=>default; }
    sealed class Bridge:IECViewBridge
    {
        readonly GameObject owner;readonly IECView view;public Bridge(GameObject owner,IECView view){this.owner=owner;this.view=view;}
        public CancellationToken DestroyCancellationToken=>default;public GameObject GameObject=>owner;public IServiceProvider ServiceProvider=>null;
        public IClientVisibilitySupporter ClientVisibilitySupporter=>null;public IEntityFadeAnimationBridge EntityFadeAnimationBridge=>null;
        public T GetView<T>() where T:class,IECView=>view as T;
        public long StartCoroutine(IEnumerator execution)=>throw new NotSupportedException();public void StopCoroutine(long id)=>throw new NotSupportedException();
    }
}
