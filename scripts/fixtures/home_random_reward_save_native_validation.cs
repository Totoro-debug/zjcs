using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Spine.Unity;
using Zjcs.Offline.Home;
using Zjcs.Offline.HomeNativeAssets;
using Zjcs.Offline.HomeNativeTime;
using Zjcs.Offline.HomeRandomRewards;
using Zjcs.Official.HomeEntityBindings;
using Zjcs.Official.HomeEntityCreation;
using Zjcs.Official.HomeFurniture;
using Zjcs.Official.HomeMainUiControls;
using Zjcs.Official.HomeNativeTime;
using Zjcs.Official.HomeRandomRewardItems;
using Zjcs.Official.HomeSceneInput;
using Zjcs.Official.HomeSkinConfiguration;
using Zjcs.Official.HomeUI;
using Zjcs.Official.ProfessionUI;
using Object=UnityEngine.Object;

public static class HomeRandomRewardSaveNativeValidation
{
    const string Key="Zjcs.HomeRandomRewardSaveNativeValidation";
    static bool started;static int checks,errors;static string output;
    static void Need(bool value,string message){if(!value)throw new Exception(message);checks++;}
    static T Field<T>(object target,string name){for(var type=target.GetType();type!=null;type=type.BaseType){var field=type.GetField(name,BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic);if(field!=null)return (T)field.GetValue(target);}throw new Exception(name);}
    public static void Run(){var prior=Environment.GetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION");SessionState.SetBool(Key+".hadEnv",prior!=null);SessionState.SetString(Key+".env",prior??"");Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION","1");SessionState.SetBool(Key,true);SessionState.SetInt(Key+".result",1);SessionState.SetFloat(Key+".deadline",(float)EditorApplication.timeSinceStartup+300);EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);Hook();EditorApplication.isPlaying=true;}
    [InitializeOnLoadMethod]static void Hook(){if(!SessionState.GetBool(Key,false))return;started=false;Application.logMessageReceived-=Observe;Application.logMessageReceived+=Observe;EditorApplication.update-=Tick;EditorApplication.update+=Tick;EditorApplication.playModeStateChanged-=Mode;EditorApplication.playModeStateChanged+=Mode;}
    static void Mode(PlayModeStateChange state){if(state!=PlayModeStateChange.EnteredEditMode||!SessionState.GetBool(Key,false))return;SessionState.SetBool(Key,false);Application.logMessageReceived-=Observe;EditorApplication.update-=Tick;EditorApplication.playModeStateChanged-=Mode;Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION",SessionState.GetBool(Key+".hadEnv",false)?SessionState.GetString(Key+".env",""):null);EditorApplication.Exit(SessionState.GetInt(Key+".result",1));}
    static void Observe(string message,string stack,LogType type){if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)errors++;}
    static void Tick(){if(EditorApplication.timeSinceStartup>SessionState.GetFloat(Key+".deadline",0)){Debug.LogError("Native save/reward flow timed out");EditorApplication.Exit(1);return;}if(started||!EditorApplication.isPlaying||EditorApplication.isCompiling)return;started=true;new GameObject("Original saved reward flow").AddComponent<Runner>().StartCoroutine(Verify());}
    sealed class Runner:MonoBehaviour{public static OfflineHomeNativeTime Clock;void Update(){Clock?.Tick();}}
    static IEnumerator Verify(){var stack=new Stack<IEnumerator>();stack.Push(Steps());bool passed=false;while(stack.Count>0){object value=null;Exception failed=null;try{var current=stack.Peek();if(!current.MoveNext()){stack.Pop();continue;}value=current.Current;if(value is IEnumerator nested){stack.Push(nested);continue;}}catch(Exception e){failed=e;}if(failed!=null){Debug.LogException(failed);break;}yield return value;}if(stack.Count==0&&errors==0){passed=true;Debug.Log("HOME_RANDOM_REWARD_SAVE_NATIVE_PASSED: "+checks+" checks; real local saved rewards, original native host and colliders, retry, grant, animation, cold restore and saved refresh");}foreach(var current in stack)(current as IDisposable)?.Dispose();Runner.Clock?.Dispose();Runner.Clock=null;if(passed)SessionState.SetInt(Key+".result",0);EditorApplication.isPlaying=false;}
    sealed class Token:IDisposable{public Action End;public void Dispose(){var action=End;End=null;action?.Invoke();}}
    sealed class Input:IInputOperationModule
    {
        public bool Enable{get;set;}public readonly HashSet<Delegate> Handlers=new HashSet<Delegate>();
        public void HookOnInput<T>(Action<T> callback)where T:IInputOperationResult=>Handlers.Add(callback);
        public void UnhookOnInput<T>(Action<T> callback)where T:IInputOperationResult=>Handlers.Remove(callback);
        public long Block<T>()where T:IInputOperationResult=>throw new Exception("No real input is used");public long Block(InputOperationLayer layer)=>throw new Exception("No real input is used");public void Unblock(long signature)=>throw new Exception("No real input is used");
    }
    sealed class Context:IHomeSceneClickContext{public bool InMyHome=>true;public bool AllNoTipWindowsClosed{get;set;}=true;}
    sealed class Modes:IHomeFurnitureViewModes{public int Active;public HomeViewMode HomeViewMode=>HomeViewMode.Owner;public IDisposable Subscribe(Action<HomeViewMode> callback){Active++;return new Token{End=()=>Active--};}}
    sealed class Items:IHomeRandomRewardItemServices,IHomeEntitySkinData,IHomeWeaponAnimationBindings
    {
        public int Active;public IHomeEntitySkinData PlayerData=>this;public HomeSkinConfig SkinConfiguration=>throw new Exception("Animal flow does not load leaf models");public IProfessionImageResourceLoader Resources=>throw new Exception("Original prefabs are loaded directly");public IHomeWeaponAnimationBindings AnimationBindings=>this;public Func<int,int,int> RandomRange=>(start,end)=>start;
        public IDisposable SubscribeEnvironmentSkinChanged(Action<HomeEnvironmentType,int> callback){Active++;return new Token{End=()=>Active--};}public IDisposable SubscribeFurnitureSkinChanged(Action<EFurniture,int> callback)=>throw new Exception("Animals do not subscribe to furniture skins");public GameObject Instantiate(GameObject prefab,Transform parent,bool worldPositionStays)=>throw new Exception("No secondary animal model");
        public int GetFurnitureSkinId(EFurniture type)=>0;public int GetThemeSkinId(HomeThemeType type)=>0;public int GetEnvironmentSkinId(HomeEnvironmentType type)=>4800;
        public Spine.Animation GetOrLoadSpineAnimation(ISkeletonComponent component,string name)=>component.Skeleton.Data.FindAnimation(name);public void UpdateAnimation(SkeletonRenderer renderer)=>((SkeletonAnimation)renderer).Update(0);public void UpdateAnimation(SkeletonGraphic graphic)=>graphic.Update(0);
    }
    static IEnumerator Capture(GameObject model,string name)
    {
        yield return null;var renderers=model.GetComponentsInChildren<Renderer>().Where(value=>value.enabled&&value.bounds.size.sqrMagnitude>0).ToArray();Need(renderers.Length>0,"Actual saved reward has native rendered geometry");var bounds=renderers[0].bounds;foreach(var renderer in renderers.Skip(1))bounds.Encapsulate(renderer.bounds);
        var go=new GameObject("Native saved reward capture");var camera=go.AddComponent<Camera>();camera.orthographic=true;camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.13f,.17f,.23f,1);camera.nearClipPlane=.01f;camera.farClipPlane=100;camera.transform.position=bounds.center+Vector3.back*20;camera.orthographicSize=Mathf.Max(bounds.extents.x,bounds.extents.y)*1.5f;var target=new RenderTexture(512,512,24);target.Create();camera.targetTexture=target;camera.aspect=1;yield return null;yield return null;
        var previous=RenderTexture.active;RenderTexture.active=target;var image=new Texture2D(512,512,TextureFormat.RGBA32,false);image.ReadPixels(new Rect(0,0,512,512),0,0);image.Apply();RenderTexture.active=previous;File.WriteAllBytes(Path.Combine(output,name+".png"),image.EncodeToPNG());var pixels=image.GetPixels32();var corner=pixels[0];Need(pixels.Count(c=>Math.Abs(c.r-corner.r)+Math.Abs(c.g-corner.g)+Math.Abs(c.b-corner.b)>35)>100,"The actual saved reward is visible in the native renderer");camera.targetTexture=null;target.Release();Object.Destroy(image);Object.Destroy(target);Object.Destroy(go);yield return null;
    }
    static OfflineHomeRandomRewardDefinition[] Catalog()=>Enumerable.Range(0,3).Select(slot=>new OfflineHomeRandomRewardDefinition{Slot=slot,Type=0,MinimumIntervalSeconds=10,MaximumIntervalSeconds=10,MaximumCount=3,Unlocked=true,Rewards=new List<OfflineHomeRewardChoice>{new OfflineHomeRewardChoice{ItemId=6015,Count=2,Weight=1}}}).ToArray();
    static OfflineHomeIncomeSession Open()=>OfflineHomeIncomeSession.Open(Path.Combine(output,"profile/home.json"),new[]{new OfflineHomeIncomeDefinition{HangUpId=1,OutputItemId=50,Unlocked=false,Rule=new HangUpIncomeRule{LevelNum=1,HourlyOutput=0,MaxStoreHours=1}}},new Dictionary<int,long>(),new HashSet<int>(),Catalog(),1010);
    static Dictionary<int,HomeRandomRewardItem> Models(HomeRandomReward host)=>Field<Dictionary<int,HomeRandomRewardItem>>(host,"mItemsDic");
    static void Click(HomeRandomRewardItem item)=>item.OnGameObjectClick((OnGameObjectClickResult)new GameObjectInputResult(item.TouchObjects.First(),Vector2.zero));
    static IEnumerator Steps()
    {
        var config=JsonUtility.FromJson<Config>(File.ReadAllText(Path.Combine(Application.dataPath,"Editor/HomeRandomRewardSaveNativeValidation/source.json")));output=Path.GetFullPath(config.output);Need(File.Exists(Path.Combine(output,".zjcs-validation.json")),"All profiles stay in this invocation's owned workspace");
        var session=OfflineHomeIncomeSession.Open(Path.Combine(output,"profile/home.json"),new[]{new OfflineHomeIncomeDefinition{HangUpId=1,OutputItemId=50,Unlocked=false,Rule=new HangUpIncomeRule{LevelNum=1,HourlyOutput=0,MaxStoreHours=1}}},new Dictionary<int,long>(),new HashSet<int>(),Catalog(),1000);session.AdvanceTo(1010);Need(session.RandomRewards.Count(value=>value.ItemId>0)==1,"One actual saved reward is due before loading the native host");
        var ground=AssetDatabase.LoadAssetAtPath<GameObject>(config.ground);var template=ground.GetComponentInChildren<HomeRandomReward>(true);Need(template,"The exact original ground supplies the reward hierarchy");
        var input=new Input();var context=new Context();var items=new Items();var modes=new Modes();int entities=0,transferred=0;var failures=new List<Exception>();HomeRandomReward host=null;OfflineHomeRandomRewardBindings bindings=null;
        Runner.Clock=new OfflineHomeNativeTime(()=>Time.deltaTime,()=>Time.timeScale);Runner.Clock.Enable();
        using(var factory=new HomeNativePrefabFactory(root=>{
            foreach(var controller in root.GetComponentsInChildren<HomeRandomReward>(true))controller.Services=bindings;
            foreach(var view in root.GetComponentsInChildren<HomeViewModeControl>(true))view.ViewModes=modes;
            foreach(var item in root.GetComponentsInChildren<HomeRandomRewardItem>(true)){item.Services=items;item.InputOperationModule=input;item.HomeData=context;}
            foreach(var sound in root.GetComponentsInChildren<EntityClickSound>(true)){sound.InputOperationModule=input;sound.Post=(_,__)=>{};}
            foreach(var clock in root.GetComponentsInChildren<HomeTimeDriveSkeletonElement>(true))clock.Publisher=Runner.Clock.Events;
        }))
        using(bindings=new OfflineHomeRandomRewardBindings(()=>session,factory.Instantiate,(start,end)=>start,list=>list.Clear(),callback=>{entities++;return new Token{End=()=>entities--};},()=>{Need(Models(host).Count==0,"Original disappearance callback runs before downstream inventory transfer");transferred++;},failures.Add))
        {
            var root=factory.Instantiate(template.gameObject,null,false);host=root.GetComponent<HomeRandomReward>();yield return null;yield return null;
            Need(host.Slots.Count==29&&host.Slots.All(slot=>slot.Transform.IsChildOf(root.transform)),"All original slot transforms remain inside the actual instantiated hierarchy");Need(Models(host).Count==1&&entities==1&&modes.Active==1,"The original host restores the actual saved reward and its subscriptions");
            var item=Models(host).Values.Single();var skeleton=Field<SkeletonAnimation>(item,"mAnimation");Need(skeleton.AnimationState.GetCurrent(0).Animation.Name==Field<string>(item,"mLoop"),"A cold-loaded saved reward starts its authored loop");yield return Capture(item.gameObject,"saved-reward-before-claim");
            context.AllNoTipWindowsClosed=false;Click(item);Need(session.Save.Inventory.Count==0&&Models(host).Count==1,"An open native window prevents the real saved reward from being claimed");context.AllNoTipWindowsClosed=true;
            var parent=Path.Combine(output,"profile");var held=Path.Combine(output,"held-profile");Directory.Move(parent,held);File.WriteAllText(parent,"Isolated failure fixture");
            try{Click(item);Need(failures.Count==1&&session.Save.Inventory.Count==0&&Models(host).Count==1&&!Field<bool>(item,"mIsGetAward"),"A real failed disk commit leaves the model and unlocks it for retry");}finally{File.Delete(parent);Directory.Move(held,parent);}
            int slot=Models(host).Keys.Single();Click(item);Need(Models(host).Count==0&&transferred==1&&session.Save.Inventory.Single(value=>value.ItemId==6015).Count==2,"The actual original collider claim commits once and removes the original host's item entry");Need(skeleton.AnimationState.GetCurrent(0).Animation.Name==Field<string>(item,"mDisappear"),"Successful saved claim starts the actual original disappearance clip");
            Click(item);Need(transferred==1&&session.Save.Inventory.Single().Count==2,"A second collider hit during disappearance cannot claim twice");float duration=skeleton.AnimationState.GetCurrent(0).Animation.Duration;yield return new WaitForSeconds(duration+.15f);Need(!item,"The original disappearance coroutine destroys the actual rendered model");
            session=Open();bindings.Synchronize();yield return null;Need(Models(host).Count==0&&session.RandomRewards.Single(value=>value.Slot==slot).ItemId==0,"Cold restoration and native home rebuilding cannot restore the claimed reward");
            session.AdvanceTo(1020);bindings.Synchronize();Need(Models(host).Count==1,"A committed local refresh event reaches the original native host");item=Models(host).Values.Single();skeleton=Field<SkeletonAnimation>(item,"mAnimation");Need(skeleton.AnimationState.GetCurrent(0).Animation.Name==Field<string>(item,"mAppear")&&!skeleton.AnimationState.GetCurrent(0).Loop,"A newly generated saved reward uses the original entry clip");duration=skeleton.AnimationState.GetCurrent(0).Animation.Duration;yield return new WaitForSeconds(duration+.15f);Need(skeleton.AnimationState.GetCurrent(0).Animation.Name==Field<string>(item,"mLoop"),"The saved refresh reaches the original loop after entry");yield return Capture(item.gameObject,"saved-reward-after-refresh");
            bindings.Synchronize();Need(Models(host).Count==1,"Repeated save observation cannot duplicate a model");session.AdvanceTo(10000);bindings.Synchronize();yield return null;Need(Models(host).Count==3,"Offline saved cycles populate native models only to the real configured cap");
            Object.Destroy(root);yield return null;yield return null;Need(entities==0&&modes.Active==0&&input.Handlers.Count==0&&items.Active==0,"Destroying the original hierarchy releases save, entity, input, weather and view-mode ownership");
        }
    }
    [Serializable]sealed class Config{public string output;public string ground;}
}
