using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using Spine.Unity;
using Zjcs.Official.HomeEntityCreation;
using Zjcs.Official.HomeEntityBindings;
using Zjcs.Official.HomeFurniture;
using Zjcs.Official.HomeMainUiControls;
using Zjcs.Official.HomeRandomRewardItems;
using Zjcs.Official.HomeSceneInput;
using Zjcs.Official.HomeSkinConfiguration;
using Zjcs.Official.HomeUI;
using Zjcs.Official.ProfessionUI;
using Object=UnityEngine.Object;

public static class HomeRandomRewardItemsValidation
{
    const string Key="Zjcs.HomeRandomRewardItemsValidation";
    static bool started; static int checks,errors;
    static void Need(bool value,string message){if(!value)throw new Exception(message);checks++;}
    static FieldInfo Field(Type type,string name){while(type!=null){var field=type.GetField(name,BindingFlags.Instance|BindingFlags.NonPublic|BindingFlags.Public);if(field!=null)return field;type=type.BaseType;}throw new Exception(name);}
    static void Set(object target,string name,object value)=>Field(target.GetType(),name).SetValue(target,value);
    static T Get<T>(object target,string name)=>(T)Field(target.GetType(),name).GetValue(target);
    static void Tap(HomeRandomRewardItem target)=>typeof(HomeRandomRewardItem).GetMethod("OnValidClick",BindingFlags.Instance|BindingFlags.NonPublic).Invoke(target,null);
    public static void Run(){SessionState.SetBool(Key,true);SessionState.SetInt(Key+".result",1);SessionState.SetFloat(Key+".deadline",(float)EditorApplication.timeSinceStartup+180);EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);Hook();EditorApplication.isPlaying=true;}
    [InitializeOnLoadMethod]static void Hook(){if(!SessionState.GetBool(Key,false))return;started=false;EditorApplication.update-=Tick;EditorApplication.update+=Tick;EditorApplication.playModeStateChanged-=Mode;EditorApplication.playModeStateChanged+=Mode;}
    static void Mode(PlayModeStateChange state){if(state!=PlayModeStateChange.EnteredEditMode||!SessionState.GetBool(Key,false))return;SessionState.SetBool(Key,false);EditorApplication.update-=Tick;EditorApplication.playModeStateChanged-=Mode;Application.logMessageReceived-=OnLog;EditorApplication.Exit(SessionState.GetInt(Key+".result",1));}
    static void OnLog(string message,string stack,LogType type){if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)errors++;}
    static void Tick(){if(EditorApplication.timeSinceStartup>SessionState.GetFloat(Key+".deadline",0)){Debug.LogError("Pickup item checks timed out");EditorApplication.Exit(1);return;}if(started||!EditorApplication.isPlaying||EditorApplication.isCompiling)return;started=true;Application.logMessageReceived+=OnLog;new GameObject("Pickup component checks").AddComponent<Runner>().StartCoroutine(Verify());}
    sealed class Runner:MonoBehaviour{}
    static IEnumerator Verify(){var steps=Steps();while(true){bool more=false;object current=null;Exception error=null;try{more=steps.MoveNext();if(more)current=steps.Current;}catch(Exception e){error=e;}if(error!=null){Debug.LogException(error);break;}if(!more){if(errors!=0){Debug.LogError("Unexpected pickup diagnostics");break;}Debug.Log("HOME_RANDOM_REWARD_ITEMS_PASSED: "+checks+" checks; original component direction, claim locking, native leaf replacement and subscription lifecycle; complete scene remains separate");SessionState.SetInt(Key+".result",0);break;}yield return current;}(steps as IDisposable)?.Dispose();EditorApplication.isPlaying=false;}
    sealed class Token:IDisposable{public Action End;bool done;public void Dispose(){if(done)return;done=true;End();}}
    sealed class Input:IInputOperationModule
    {
        public bool Enable{get;set;}public int Hooks,Unhooks;
        public void HookOnInput<T>(Action<T> callback)where T:IInputOperationResult{Hooks++;}
        public void UnhookOnInput<T>(Action<T> callback)where T:IInputOperationResult{Unhooks++;}
        public long Block<T>()where T:IInputOperationResult=>throw new Exception("No pickup input blocking");
        public long Block(InputOperationLayer layer)=>throw new Exception("No pickup input blocking");
        public void Unblock(long signature)=>throw new Exception("No pickup input blocking");
    }
    sealed class Context:IHomeSceneClickContext{public bool InMyHome=>true;public bool AllNoTipWindowsClosed=>true;}
    sealed class Handle<T>:IProfessionAssetOperation<T> where T:Object
    {
        public T Result{get;set;}public int Disposals;public bool IsValid=>true;public int Status=>1;
        public event Action<IProfessionAssetOperation<T>> Completed{add{}remove{}}
        public void Dispose(){Disposals++;}
    }
    sealed class Services:IHomeRandomRewardItemServices,IHomeEntitySkinData,IProfessionImageResourceLoader
    {
        public int Skin=6001,Weather=4800,RandomValue,RandomCalls,Loads,Disposed,Subscriptions;
        public readonly List<string> Calls=new List<string>();
        public readonly Dictionary<string,GameObject> Prefabs=new Dictionary<string,GameObject>();
        public readonly List<Handle<GameObject>> Handles=new List<Handle<GameObject>>();
        public Action<HomeEnvironmentType,int> Environment;public Action<EFurniture,int> Furniture;
        public IHomeEntitySkinData PlayerData=>this;public HomeSkinConfig SkinConfiguration{get;set;}
        public IProfessionImageResourceLoader Resources=>this;public IHomeWeaponAnimationBindings AnimationBindings{get;set;}
        public Func<int,int,int> RandomRange=>(start,end)=>{Need(start==0&&end==100,"Direction retains original integer random bounds");RandomCalls++;return RandomValue;};
        public int GetFurnitureSkinId(EFurniture type)=>Skin;public int GetThemeSkinId(HomeThemeType type)=>0;public int GetEnvironmentSkinId(HomeEnvironmentType type)=>Weather;
        public IDisposable SubscribeEnvironmentSkinChanged(Action<HomeEnvironmentType,int> callback){Subscriptions++;Calls.Add("environment");Environment+=callback;return new Token{End=()=>{Disposed++;Environment-=callback;}};}
        public IDisposable SubscribeFurnitureSkinChanged(Action<EFurniture,int> callback){Subscriptions++;Calls.Add("furniture");Furniture+=callback;return new Token{End=()=>{Disposed++;Furniture-=callback;}};}
        public GameObject Instantiate(GameObject prefab,Transform parent,bool worldPositionStays){Need(!worldPositionStays,"Leaf placement retains local prefab transform");Calls.Add("instantiate");return Object.Instantiate(prefab,parent,worldPositionStays);}
        public IProfessionAssetOperation<T> LoadAssetByGuid<T>(string guid)where T:Object{Loads++;Calls.Add("load");var handle=new Handle<GameObject>{Result=Prefabs[guid]};Handles.Add(handle);return (IProfessionAssetOperation<T>)(object)handle;}
        public IProfessionAssetOperation<T> LoadAsset<T>(string path)where T:Object=>throw new Exception("Original leaves use their GUID");
        public IProfessionAssetOperation<T> LoadAssetAsync<T>(string path)where T:Object=>throw new Exception("Original leaves load synchronously");
        public IProfessionAssetOperation<T> LoadAssetAsyncByGuid<T>(string path)where T:Object=>throw new Exception("Original leaves load synchronously");
    }
    static GameObject Build<T>(Services services,Input input,out T item)where T:HomeRandomRewardItem
    {
        var root=new GameObject(typeof(T).Name);root.SetActive(false);item=root.AddComponent<T>();item.Services=services;item.HomeData=new Context();item.InputOperationModule=input;
        var model=new GameObject("Model");model.transform.SetParent(root.transform,false);model.transform.localScale=new Vector3(2,3,4);Set(item,"mModel",model.transform);return root;
    }
    sealed class Animations:IHomeWeaponAnimationBindings
    {
        public Spine.Animation GetOrLoadSpineAnimation(ISkeletonComponent component,string name)=>component.Skeleton.Data.FindAnimation(name);
        public void UpdateAnimation(SkeletonRenderer renderer){((SkeletonAnimation)renderer).Update(0);}
        public void UpdateAnimation(SkeletonGraphic graphic){graphic.Update(0);}
    }
    static IEnumerator CheckAnimal(JObject source)
    {
        SkeletonDataAsset asset=null;Spine.Animation[] clips=null;
        foreach(var id in AssetDatabase.FindAssets("t:SkeletonDataAsset",source["skeletonRoots"].Values<string>().ToArray())){
            var candidate=AssetDatabase.LoadAssetAtPath<SkeletonDataAsset>(AssetDatabase.GUIDToAssetPath(id));var data=candidate.GetSkeletonData(false);
            if(data==null)continue;var available=data.Animations.Where(a=>a.Duration>0&&a.Duration<5).OrderBy(a=>a.Duration).Take(2).ToArray();
            if(available.Length<2||data.Skins.Count==0)continue;asset=candidate;clips=available;break;
        }
        Need(asset,"Animal animation checks require an actual original Spine skeleton and two bounded-duration clips");
        var services=new Services{Weather=4800,AnimationBindings=new Animations()};var input=new Input();var root=Build<HomeRandomAnimalRewardItem>(services,input,out var item);
        var model=Get<Transform>(item,"mModel");var skeleton=model.gameObject.AddComponent<SkeletonAnimation>();skeleton.skeletonDataAsset=asset;skeleton.Initialize(true);
        var skins=new MonoDictionary<int,string>();skins.Add(4800,skeleton.Skeleton.Data.Skins.Items[0].Name);
        Set(item,"mAnimation",skeleton);Set(item,"mWeatherSkinDict",skins);Set(item,"mAppear",clips[0].Name);Set(item,"mLoop",clips[1].Name);Set(item,"mDisappear",clips[0].Name);
        var slot=new HomeRandomRewardSlot{Index=3,Dir=HomeRewardDir.Right,SortingOrder=54};
        item.Init(slot,_=>{},true);var track=skeleton.AnimationState.GetCurrent(0);
        Need(track.Animation.Name==clips[1].Name&&track.Loop&&track.TrackTime>=0&&track.TrackTime<=track.Animation.Duration,"Immediate animal starts the loop at an original Unity random offset");
        Need(skeleton.GetComponent<MeshRenderer>().sortingOrder==54,"Animal uses its native mesh renderer sorting order");
        root.SetActive(true);yield return null;Need(services.Subscriptions==1,"Enabled animal subscribes to weather changes");
        services.Environment(HomeEnvironmentType.Weather,4800);Need(skeleton.Skeleton.Skin.Name==skins[4800],"Configured weather applies the native Spine skin");
        services.Environment(HomeEnvironmentType.Weather,-123);Need(skeleton.Skeleton.Skin.Name==skins[4800],"Unconfigured weather preserves the current animal skin");
        item.Init(slot,_=>{},false);track=skeleton.AnimationState.GetCurrent(0);Need(track.Animation.Name==clips[0].Name&&!track.Loop,"Generated animal begins the nonlooping entry animation");
        yield return new WaitForSeconds(clips[0].Duration+.15f);track=skeleton.AnimationState.GetCurrent(0);Need(track.Animation.Name==clips[1].Name&&track.Loop,"Entry completion switches to the loop after the actual clip duration");
        root.SetActive(false);Need(services.Disposed==1,"Disabled animal releases its weather subscription");root.SetActive(true);yield return null;Need(services.Subscriptions==2,"Re-enabled animal acquires a fresh weather subscription");
        item.Disappear();Need(root&&skeleton.AnimationState.GetCurrent(0).Animation.Name==clips[0].Name&&!skeleton.AnimationState.GetCurrent(0).Loop,"Pickup begins the original nonlooping disappearance before object destruction");
        yield return new WaitForSeconds(clips[0].Duration+.15f);Need(!root&&services.Disposed==2&&input.Unhooks==1,"Animal is destroyed after its actual disappearance duration and releases its subscriptions");
    }
    sealed class Probe:HomeRandomRewardItem
    {
        public bool Immediate,Disappeared;public int Order;
        protected override void Appear(bool immediately){Immediate=immediately;base.Appear(immediately);}
        protected override void SetOrder(int order){Order=order;}
        public override void Disappear(){Disappeared=true;Object.Destroy(gameObject);}
    }
    sealed class Owner:IHomeRandomRewardServices
    {
        public bool Own=true;public bool InMyHome=>Own;public int RandomCalls,Subscriptions,Disposed,Claims;
        public Action<int> Generated;public Action Changed;public Action<HomeEntityData> Added;public Action<int> Complete;
        public readonly Dictionary<int,int> Rewards=new Dictionary<int,int>();public readonly List<Probe> Created=new List<Probe>();
        public readonly List<string> Calls=new List<string>();public readonly List<HomeRandomRewardSlotData> SlotData=new List<HomeRandomRewardSlotData>();
        public Services Items;public Input Input;
        public Func<int,int,int> RandomRange=>(start,end)=>{Need(start==0&&end==2,"Host retains original random prefab bounds");RandomCalls++;return 1;};
        public bool TryGetRewardItem(int slot,out int itemId)=>Rewards.TryGetValue(slot,out itemId);
        public IDisposable SubscribeRewardGenerated(Action<int> callback){Subscriptions++;Generated+=callback;return new Token{End=()=>{Disposed++;Generated-=callback;}};}
        public IDisposable SubscribePostHomeChange(Action callback){Subscriptions++;Changed+=callback;return new Token{End=()=>{Disposed++;Changed-=callback;}};}
        public IDisposable SubscribeEntityDataAdded(Action<HomeEntityData> callback){Subscriptions++;Added+=callback;return new Token{End=()=>{Disposed++;Added-=callback;}};}
        public void GetSlotData(List<HomeRandomRewardSlotData> target){Calls.Add("slot-data");target.Clear();target.AddRange(SlotData);}
        public GameObject Instantiate(GameObject prefab,Transform parent,bool worldPositionStays){Calls.Add("instantiate");Need(!worldPositionStays,"Host places rewards in local slot coordinates");var result=Object.Instantiate(prefab,parent,false);var probe=result.GetComponent<Probe>();probe.Services=Items;probe.InputOperationModule=Input;probe.HomeData=new Context();Created.Add(probe);result.SetActive(true);return result;}
        public void Claim(List<int> slots,Action<int> completed){Need(slots.Count==1&&slots[0]==0,"Original click claim contains exactly its slot");Claims++;Complete=completed;}
    }
    static IEnumerator CheckOwner()
    {
        var services=new Services();var input=new Input();var prefabA=Build<Probe>(services,input,out _);var prefabB=Build<Probe>(services,input,out _);prefabA.name="A";prefabB.name="B";
        var root=new GameObject("Original pickup owner");root.SetActive(false);var owner=new Owner{Items=services,Input=input};owner.Rewards.Add(0,6015);owner.Rewards.Add(1,6015);
        var host=root.AddComponent<HomeRandomReward>();host.Services=owner;host.Slots=new List<HomeRandomRewardSlot>();
        for(int i=0;i<3;i++){var node=new GameObject("Slot"+i);node.transform.SetParent(root.transform,false);host.Slots.Add(new HomeRandomRewardSlot{Transform=node.transform,PrefabIndex=i==0?0:-1,SortingOrder=20+i});}
        host.ItemPrefabDict=new MonoDictionary<int,List<GameObject>>();host.ItemPrefabDict.Add(6015,new List<GameObject>{prefabA,prefabB});
        var marker=new GameObject("Furniture slot override");marker.transform.position=new Vector3(14,18,2);var data=marker.AddComponent<HomeRandomRewardSlotData>();var positions=new MonoDictionary<int,Transform>();positions.Add(1,marker.transform);positions.Add(99,marker.transform);Set(data,"mSlotTransformDict",positions);owner.SlotData.Add(data);
        root.SetActive(true);yield return null;
        Need(owner.Created.Count==2&&owner.Created.All(p=>p.Immediate),"Initial owner creates only occupied slots with immediate entry");
        Need(owner.Created[0].name=="A(Clone)"&&owner.Created[1].name=="B(Clone)"&&owner.RandomCalls==1,"Fixed prefab bypasses random selection; random slot selects its original list entry");
        Need(owner.Calls.SequenceEqual(new[]{"instantiate","instantiate","slot-data"}),"Original initialization creates rewards before applying furniture slot data");
        Need(host.Slots[1].Transform.position==marker.transform.position&&host.Slots.Select((s,i)=>s.Index==i).All(v=>v),"Original slot indexes and world-position override are retained");
        marker.transform.position+=Vector3.right;owner.Added(data);Need(host.Slots[1].Transform.position==marker.transform.position,"Entity addition reapplies the new furniture's reward slot positions");
        var old=owner.Created[0];owner.Generated(0);var current=owner.Created.Last();Need(!current.Immediate&&current.Order==20,"Generated reward plays entry and retains the authored sorting order");yield return null;Need(!old,"Replacing a generated slot destroys its previous item");
        Tap(current);Tap(current);Need(owner.Claims==1,"Host locks a claim before the local completion callback");owner.Complete(500);Tap(current);Need(owner.Claims==2,"Failed completion unlocks the same reward for retry");owner.Complete(1158);Need(current.Disappeared,"Original already-claimed response follows the successful disappear path");yield return null;
        owner.Generated(0);current=owner.Created.Last();Tap(current);owner.Complete(0);Need(current.Disappeared,"Successful completion follows the native disappear path");yield return null;
        owner.Own=false;owner.Changed();yield return null;Need(owner.Created.Last().Immediate,"Changing homes rebuilds occupied rewards immediately");
        var other=owner.Created.Last();Need(Get<Action<int>>(other,"mGetAward")==null,"Other-home reward binds no local claim callback");
        Object.Destroy(root);Object.Destroy(marker);Object.Destroy(prefabA);Object.Destroy(prefabB);yield return null;Need(owner.Subscriptions==3&&owner.Disposed==3,"Destroy releases generated, home-change and entity-data subscriptions");
    }
    static IEnumerator RenderLeaves(JObject source,Services services)
    {
        string folder=source.Value<string>("renderFolder");if(string.IsNullOrEmpty(folder))yield break;
        var cameraObject=new GameObject("Native leaf capture camera");var camera=cameraObject.AddComponent<Camera>();camera.orthographic=true;camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.13f,.17f,.23f,1);camera.nearClipPlane=.01f;camera.farClipPlane=100;camera.cullingMask=-1;
        var texture=new RenderTexture(512,512,24,RenderTextureFormat.ARGB32);texture.Create();camera.targetTexture=texture;camera.aspect=1;
        foreach(var row in source["leaves"]){
            var instance=Object.Instantiate(services.Prefabs[row.Value<string>("guid")]);instance.SetActive(true);yield return null;
            var renderers=instance.GetComponentsInChildren<SpriteRenderer>().Where(r=>r.enabled).ToArray();Need(renderers.Length>0,"Native leaf capture contains enabled original sprite renderers");
            var bounds=renderers[0].bounds;foreach(var renderer in renderers.Skip(1))bounds.Encapsulate(renderer.bounds);Need(bounds.size.sqrMagnitude>0,"Native leaf bounds survive original sprite import");
            camera.transform.position=bounds.center+Vector3.back*20;camera.transform.rotation=Quaternion.identity;camera.orthographicSize=Mathf.Max(bounds.extents.x,bounds.extents.y)*1.2f;
            yield return null;yield return null;
            var previous=RenderTexture.active;RenderTexture.active=texture;var pixels=new Texture2D(512,512,TextureFormat.RGBA32,false);pixels.ReadPixels(new Rect(0,0,512,512),0,0);pixels.Apply();RenderTexture.active=previous;
            File.WriteAllBytes(Path.Combine(folder,instance.name.Replace("(Clone)","")+".png"),pixels.EncodeToPNG());
            var colors=pixels.GetPixels32();var corner=colors[0];int visible=colors.Count(c=>Mathf.Abs(c.r-corner.r)+Mathf.Abs(c.g-corner.g)+Mathf.Abs(c.b-corner.b)>35);
            Need(visible>100,"Actual native leaf render contains visible source geometry: "+instance.name);
            Object.Destroy(pixels);Object.Destroy(instance);yield return null;
        }
        camera.targetTexture=null;texture.Release();Object.Destroy(texture);Object.Destroy(cameraObject);
    }
    static IEnumerator Steps()
    {
        var services=new Services();var input=new Input();var root=Build<HomeRandomRewardItem>(services,input,out var item);
        int claimed=-1;var slot=new HomeRandomRewardSlot{Index=7,Dir=HomeRewardDir.None,SortingOrder=12};
        item.Init(slot,id=>claimed=id,true);var model=Get<Transform>(item,"mModel");Need(model.localScale==new Vector3(2,3,4),"None direction preserves the native scale");
        slot.Dir=HomeRewardDir.Left;item.Init(slot,id=>claimed=id,true);Need(model.localScale==new Vector3(-2,3,4),"Left changes only the horizontal sign");
        item.Init(slot,id=>claimed=id,true);Need(model.localScale.x==-2,"Repeated left initialization is idempotent");
        slot.Dir=HomeRewardDir.Right;item.Init(slot,id=>claimed=id,true);Need(model.localScale==new Vector3(2,3,4),"Right preserves scale magnitude and other axes");
        slot.Dir=HomeRewardDir.Random;services.RandomValue=3;item.Init(slot,id=>claimed=id,true);Need(model.localScale.x==-2,"Odd original random result flips the current horizontal direction");
        services.RandomValue=4;item.Init(slot,id=>claimed=id,true);Need(model.localScale.x==-2&&services.RandomCalls==2,"Even random result preserves the current direction");
        Tap(item);Need(claimed==7,"Click uses the initialized slot index");claimed=-1;item.SetGetAwardStatus(true);Tap(item);Need(claimed==-1,"In-flight claim suppresses duplicate pickup");item.SetGetAwardStatus(false);Tap(item);Need(claimed==7,"A failed claim can release its click lock");
        root.SetActive(true);yield return null;Need(input.Hooks==1,"Original clickable base registers input on Start");Object.Destroy(root);yield return null;Need(input.Unhooks==1,"Destroy releases the input registration");
        yield return CheckOwner();

        var source=JObject.Parse(File.ReadAllText(Path.Combine(Application.dataPath,"Editor/HomeRandomRewardItemsValidation/source.json")));
        yield return CheckAnimal(source);
        var config=AssetDatabase.LoadAssetAtPath<HomeSkinConfig>(source.Value<string>("configuration"));Need(config,"Use the complete original skin configuration");
        services=new Services{SkinConfiguration=config};
        foreach(var row in source["leaves"]){var prefab=AssetDatabase.LoadAssetAtPath<GameObject>(row.Value<string>("prefab"));Need(prefab,"Each configured original leaf prefab imports");Need(prefab.GetComponentsInChildren<SpriteRenderer>(true).Length>0,"Each original leaf retains its renderers");services.Prefabs.Add(row.Value<string>("guid"),prefab);}
        var groups=source["groups"];int replacements=0;
        input=new Input();root=Build<HomeRandomClutterRewardItem>(services,input,out var leaf);Set(leaf,"mViewSlot",Get<Transform>(leaf,"mModel"));Set(leaf,"mIndex",0);
        var first=groups[0];services.Skin=first.Value<int>("SkinId");services.Weather=first["WeatherPrefabsProxyDict"]["mSerializeBuffer"][0].Value<int>("Key");
        root.SetActive(true);yield return null;
        Need(services.Calls.Take(4).SequenceEqual(new[]{"load","instantiate","furniture","environment"}),"Original leaf view loads before event subscriptions");
        slot=new HomeRandomRewardSlot{Index=0,Dir=HomeRewardDir.None,SortingOrder=37};leaf.Init(slot,_=>{},true);
        foreach(var group in groups)foreach(var weather in group["WeatherPrefabsProxyDict"]["mSerializeBuffer"]){
            services.Skin=group.Value<int>("SkinId");services.Weather=weather.Value<int>("Key");services.Furniture?.Invoke(EFurniture.FruitTree,services.Skin);services.Environment?.Invoke(HomeEnvironmentType.Weather,services.Weather);yield return null;
            var go=Get<GameObject>(leaf,"mGo");string expected=config.GetLeavePrefab(services.Skin,services.Weather,0).AssetGuid;
            Need(go&&go.name==services.Prefabs[expected].name+"(Clone)","Tree/weather events select the exact configured native leaf");
            var sorting=go.GetComponent<SortingGroup>();Need(sorting?sorting.sortingOrder==37:go.GetComponentInChildren<SpriteRenderer>().sortingOrder==37,"Replacement reapplies the slot sorting order");
            int loads=services.Loads;services.Environment?.Invoke(HomeEnvironmentType.Weather,services.Weather);Need(services.Loads==loads,"Unchanged skin/weather does not reload the native model");replacements++;
        }
        Need(replacements==12,"Exercise every original configured weather list");Need(services.Handles.Take(services.Handles.Count-1).All(h=>h.Disposals==1),"Each replacement disposes its previous asset handle exactly once");
        root.SetActive(false);Need(services.Disposed==2,"Disable releases both original subscriptions");int before=services.Loads;services.Environment?.Invoke(HomeEnvironmentType.Weather,-1);Need(services.Loads==before,"Disabled leaf no longer reacts to weather events");
        root.SetActive(true);yield return null;Need(services.Subscriptions==4,"Re-enable obtains a fresh pair of subscriptions");leaf.Disappear();yield return null;Need(!root&&services.Disposed==4&&input.Unhooks==1,"Leaf pickup destroys its native object and releases event/input subscriptions");
        yield return RenderLeaves(source,services);
    }
}
