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
using Spine.Unity;
using Zjcs.Official.HomeEntityCreation;
using Zjcs.Official.HomeFurniture;
using Zjcs.Official.HomeMainUiControls;
using Zjcs.Official.HomeNativeTime;
using Zjcs.Official.HomeRandomRewardItems;
using Zjcs.Official.HomeSceneInput;
using Zjcs.Official.HomeSkinConfiguration;
using Zjcs.Official.HomeUI;
using Zjcs.Official.HomeVisitorHost;
using Zjcs.Official.HomeVisitorViews;
using Zjcs.Official.ProfessionUI;
using Zjcs.Offline.HomeNativeAssets;
using Zjcs.Offline.HomeNativeTime;
using Object=UnityEngine.Object;

public static class HomeGroundNativeValidation
{
    const string Key="Zjcs.HomeGroundNativeValidation";
    static bool started;static int checks,errors;static string output;
    static void Need(bool value,string message){if(!value)throw new Exception(message);checks++;}
    static FieldInfo Field(Type type,string name){while(type!=null){var field=type.GetField(name,BindingFlags.Instance|BindingFlags.NonPublic|BindingFlags.Public);if(field!=null)return field;type=type.BaseType;}throw new Exception(name);}
    static T Get<T>(object target,string name)=>(T)Field(target.GetType(),name).GetValue(target);
    public static void Run(){var previous=Environment.GetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION");SessionState.SetBool(Key+".hadEnvironment",previous!=null);SessionState.SetString(Key+".environment",previous??"");Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION","1");SessionState.SetBool(Key,true);SessionState.SetInt(Key+".result",1);SessionState.SetFloat(Key+".deadline",(float)EditorApplication.timeSinceStartup+300);EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);Hook();EditorApplication.isPlaying=true;}
    [InitializeOnLoadMethod]static void Hook(){if(!SessionState.GetBool(Key,false))return;started=false;Application.logMessageReceived-=OnLog;Application.logMessageReceived+=OnLog;EditorApplication.update-=Tick;EditorApplication.update+=Tick;EditorApplication.playModeStateChanged-=Mode;EditorApplication.playModeStateChanged+=Mode;}
    static void Mode(PlayModeStateChange state){if(state!=PlayModeStateChange.EnteredEditMode||!SessionState.GetBool(Key,false))return;SessionState.SetBool(Key,false);EditorApplication.update-=Tick;EditorApplication.playModeStateChanged-=Mode;Application.logMessageReceived-=OnLog;Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION",SessionState.GetBool(Key+".hadEnvironment",false)?SessionState.GetString(Key+".environment",""):null);EditorApplication.Exit(SessionState.GetInt(Key+".result",1));}
    static void OnLog(string message,string stack,LogType type){if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)errors++;}
    static void Tick(){if(EditorApplication.timeSinceStartup>SessionState.GetFloat(Key+".deadline",0)){Debug.LogError("Native ground resource checks timed out");EditorApplication.Exit(1);return;}if(started||!EditorApplication.isPlaying||EditorApplication.isCompiling)return;started=true;new GameObject("Native ground resource checks").AddComponent<Runner>().StartCoroutine(Verify());}
    sealed class Runner:MonoBehaviour{public static OfflineHomeNativeTime Clock;void Update(){Clock?.Tick();}}
    static IEnumerator Verify(){var steps=Steps();while(true){bool more=false;object current=null;Exception error=null;try{more=steps.MoveNext();if(more)current=steps.Current;}catch(Exception e){error=e;}if(error!=null){Debug.LogException(error);break;}if(!more){if(errors!=0){Debug.LogError("Unexpected native ground resource diagnostics");break;}Debug.Log("HOME_GROUND_NATIVE_PASSED: "+checks+" checks; actual prefab/component references and original native animal animation, weather, click and destruction; enclosing ground scene remains separate");SessionState.SetInt(Key+".result",0);break;}yield return current;}(steps as IDisposable)?.Dispose();Runner.Clock?.Dispose();Runner.Clock=null;EditorApplication.isPlaying=false;}
    sealed class Input:IInputOperationModule
    {
        public bool Enable{get;set;}public readonly HashSet<Delegate> Handlers=new HashSet<Delegate>();
        public void HookOnInput<T>(Action<T> callback)where T:IInputOperationResult{Need(Handlers.Add(callback),"Original native input callback registers once");}
        public void UnhookOnInput<T>(Action<T> callback)where T:IInputOperationResult{Need(Handlers.Remove(callback),"Original native input callback releases once");}
        public long Block<T>()where T:IInputOperationResult=>throw new Exception("No blocking belongs to a pickup");public long Block(InputOperationLayer layer)=>throw new Exception("No blocking belongs to a pickup");public void Unblock(long signature)=>throw new Exception("No blocking belongs to a pickup");
    }
    sealed class ClickContext:IHomeSceneClickContext{public bool InMyHome{get;set;}=true;public bool AllNoTipWindowsClosed{get;set;}=true;}
    sealed class Token:IDisposable{public Action End;public void Dispose(){var action=End;End=null;action?.Invoke();}}
    sealed class Services:IHomeRandomRewardItemServices,IHomeEntitySkinData,IHomeWeaponAnimationBindings
    {
        public int Weather,Disposed,Subscribed;public Action<HomeEnvironmentType,int> Changed;
        public IHomeEntitySkinData PlayerData=>this;public HomeSkinConfig SkinConfiguration=>throw new Exception("Animals do not select leaf models");public IProfessionImageResourceLoader Resources=>throw new Exception("Native animal prefabs are already loaded");public IHomeWeaponAnimationBindings AnimationBindings=>this;public Func<int,int,int> RandomRange=>(start,end)=>start;
        public IDisposable SubscribeEnvironmentSkinChanged(Action<HomeEnvironmentType,int> callback){Subscribed++;Changed+=callback;return new Token{End=()=>{Disposed++;Changed-=callback;}};}
        public IDisposable SubscribeFurnitureSkinChanged(Action<EFurniture,int> callback)=>throw new Exception("Animal weather binding must not subscribe to furniture changes");
        public GameObject Instantiate(GameObject prefab,Transform parent,bool worldPositionStays)=>throw new Exception("Native animal has no secondary model replacement");
        public int GetFurnitureSkinId(EFurniture type)=>0;public int GetThemeSkinId(HomeThemeType type)=>0;public int GetEnvironmentSkinId(HomeEnvironmentType type)=>Weather;
        public Spine.Animation GetOrLoadSpineAnimation(ISkeletonComponent component,string name)=>component.Skeleton.Data.FindAnimation(name);
        public void UpdateAnimation(SkeletonRenderer renderer)=>((SkeletonAnimation)renderer).Update(0);public void UpdateAnimation(SkeletonGraphic graphic)=>graphic.Update(0);
    }
    static IEnumerator Capture(GameObject instance,string name)
    {
        yield return null;
        var renderers=instance.GetComponentsInChildren<Renderer>().Where(r=>r.enabled&&r.bounds.size.sqrMagnitude>0).ToArray();Need(renderers.Length>0,"Native animal has actual rendered geometry: "+name);
        var bounds=renderers[0].bounds;foreach(var renderer in renderers.Skip(1))bounds.Encapsulate(renderer.bounds);
        var cameraObject=new GameObject("Original animal capture");var camera=cameraObject.AddComponent<Camera>();camera.orthographic=true;camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.13f,.17f,.23f,1);camera.nearClipPlane=.01f;camera.farClipPlane=100;camera.transform.position=bounds.center+Vector3.back*20;camera.orthographicSize=Mathf.Max(bounds.extents.x,bounds.extents.y)*1.5f;
        var texture=new RenderTexture(512,512,24);texture.Create();camera.targetTexture=texture;camera.aspect=1;yield return null;yield return null;
        var previous=RenderTexture.active;RenderTexture.active=texture;var image=new Texture2D(512,512,TextureFormat.RGBA32,false);image.ReadPixels(new Rect(0,0,512,512),0,0);image.Apply();RenderTexture.active=previous;
        File.WriteAllBytes(Path.Combine(output,name+".png"),image.EncodeToPNG());var pixels=image.GetPixels32();var corner=pixels[0];Need(pixels.Count(c=>Mathf.Abs(c.r-corner.r)+Mathf.Abs(c.g-corner.g)+Mathf.Abs(c.b-corner.b)>35)>100,"Actual native animal render is visible: "+name);
        camera.targetTexture=null;texture.Release();Object.Destroy(texture);Object.Destroy(image);Object.Destroy(cameraObject);yield return null;
    }
    static IEnumerator Steps()
    {
        Need(UnityEngine.Rendering.GraphicsSettings.currentRenderPipeline,"Native model rendering uses the project's actual configured render pipeline");
        var source=JObject.Parse(File.ReadAllText(Path.Combine(Application.dataPath,"Editor/HomeGroundNativeValidation/source.json")));
        output=source.Value<string>("output");int groundCount=0,animalCount=0,visitorCount=0;
        var prefabs=new List<GameObject>();
        foreach(var row in source["prefabs"]){var prefab=AssetDatabase.LoadAssetAtPath<GameObject>(row.Value<string>("prefab").Substring(6));Need(prefab,"Native ground dependency imports: "+row.Value<string>("name"));Need(prefab.GetComponentsInChildren<MonoBehaviour>(true).All(component=>component),"Every original ground dependency has an actual runtime script: "+prefab.name);prefabs.Add(prefab);
            var reward=prefab.GetComponentInChildren<HomeRandomReward>(true);if(reward){groundCount++;Need(reward.Slots.Count==29,"Original ground retains all 29 authored slots; reward caps are independent of the scene slot count");Need(reward.Slots.All(slot=>slot.Transform),"Every original reward slot retains its own transform");Need(reward.ItemPrefabDict.Values.SelectMany(list=>list).All(item=>item&&item.GetComponent<HomeRandomRewardItem>()),"Every original item entry points to its actual native pickup controller");Need(prefab.GetComponentInChildren<HomeVisitorManagerMono>(true),"Original ground retains its native visitor manager");}
            if(prefab.GetComponent<HomeVisitorView>())visitorCount++;
        }
        Need(groundCount==6&&visitorCount==2,"All selectable grounds and both original visitor view templates import");
        var tipTypes=new HashSet<string>();
        foreach(var path in AssetDatabase.GetAllAssetPaths().Where(path=>path.StartsWith("Assets/Official/Home/Ground/Current/Graph/",StringComparison.Ordinal)&&path.EndsWith(".asset",StringComparison.Ordinal))){
            var asset=AssetDatabase.LoadAssetAtPath<ScriptableObject>(path);Need(asset,"Every original visitor graph asset imports");
            using(var serialized=new SerializedObject(asset)){
                var property=serialized.FindProperty("TipDotNode");
                if(property==null||property.propertyType!=SerializedPropertyType.ManagedReference)continue;
                var node=property.managedReferenceValue;
                Need(node!=null,"An original visitor graph node retains its managed-reference implementation");
                if(node.GetType().Namespace=="Zjcs.Official.HomeVisitorPresenceTips")tipTypes.Add(node.GetType().Name);
            }
        }
        Need(tipTypes.SetEquals(new[]{"TipDotHomeHasNpcConditionNode","TipDotHomeHasBlessingCardItemConditionNode"}),"The actual native visitor graph restores both original presence and blessing-card condition types");
        Runner.Clock=new OfflineHomeNativeTime(()=>Time.deltaTime,()=>Time.timeScale);Runner.Clock.Enable();
        foreach(var prefab in prefabs.Where(p=>p.GetComponent<HomeRandomAnimalRewardItem>())){
            animalCount++;var services=new Services();var input=new Input();var context=new ClickContext();int claimed=-1;
            var skinMap=Get<MonoDictionary<int,string>>(prefab.GetComponent<HomeRandomAnimalRewardItem>(),"mWeatherSkinDict");services.Weather=skinMap.Count==0?4800:skinMap.Keys.First();
            using(var factory=new HomeNativePrefabFactory(root=>{
                foreach(var target in root.GetComponentsInChildren<HomeRandomRewardItem>(true)){target.Services=services;target.InputOperationModule=input;target.HomeData=context;}
                foreach(var sound in root.GetComponentsInChildren<EntityClickSound>(true)){sound.InputOperationModule=input;sound.Post=(_,__)=>{};}
                foreach(var clock in root.GetComponentsInChildren<HomeTimeDriveSkeletonElement>(true))clock.Publisher=Runner.Clock.Events;
            })){
                var instance=factory.Instantiate(prefab,null,false);var animal=instance.GetComponent<HomeRandomAnimalRewardItem>();
                var slot=new HomeRandomRewardSlot{Index=animalCount,Dir=HomeRewardDir.Left,SortingOrder=40+animalCount};animal.Init(slot,index=>claimed=index,true);yield return null;
                var skeleton=Get<SkeletonAnimation>(animal,"mAnimation");string loop=Get<string>(animal,"mLoop"),appear=Get<string>(animal,"mAppear"),disappear=Get<string>(animal,"mDisappear");
                Need(skeleton&&skeleton.Skeleton!=null&&skeleton.AnimationState.GetCurrent(0).Animation.Name==loop,"Original animal initializes its actual native skeleton and authored loop");Need(skeleton.GetComponent<MeshRenderer>().sortingOrder==slot.SortingOrder,"Original animal retains the slot sorting order");
                foreach(var weather in skinMap){services.Changed(HomeEnvironmentType.Weather,weather.Key);Need(skeleton.Skeleton.Skin.Name==weather.Value,"Every authored weather skin exists in the actual animal skeleton");}
                var model=Get<Transform>(animal,"mModel");Need(model.localScale.x<=0,"Native animal direction uses the original model transform");
                yield return Capture(instance,prefab.name+"-loop");
                var target=animal.TouchObjects.FirstOrDefault();Need(target,"Original animal retains a clickable collider object");
                // A direct process-local click result exercises the original gate,
                // including a closed-window and foreign-home rejection.
                var click=(OnGameObjectClickResult)new GameObjectInputResult(target,Vector2.zero);
                context.AllNoTipWindowsClosed=false;animal.OnGameObjectClick(click);Need(claimed==-1,"An open native window blocks a pickup click");context.AllNoTipWindowsClosed=true;context.InMyHome=false;animal.OnGameObjectClick(click);Need(claimed==-1,"Foreign-home interaction cannot collect the reward");context.InMyHome=true;animal.OnGameObjectClick(click);Need(claimed==animalCount,"An original collider hit reaches the actual slot claim");
                animal.Init(slot,index=>claimed=index,false);Need(skeleton.AnimationState.GetCurrent(0).Animation.Name==appear&&!skeleton.AnimationState.GetCurrent(0).Loop,"Actual generated animal uses its authored entry animation");float duration=skeleton.AnimationState.GetCurrent(0).Animation.Duration;yield return new WaitForSeconds(duration+.15f);Need(skeleton.AnimationState.GetCurrent(0).Animation.Name==loop&&skeleton.AnimationState.GetCurrent(0).Loop,"Actual entry clip finishes before its authored loop");
                animal.Disappear();Need(skeleton.AnimationState.GetCurrent(0).Animation.Name==disappear&&!skeleton.AnimationState.GetCurrent(0).Loop,"Actual pickup starts its authored disappearance clip");duration=skeleton.AnimationState.GetCurrent(0).Animation.Duration;yield return new WaitForSeconds(duration+.15f);Need(!instance&&services.Disposed==services.Subscribed&&input.Handlers.Count==0,"Actual native disappearance releases its object, input and weather subscriptions");
            }
        }
        Need(animalCount==9,"Every original animal variant referenced by the selectable grounds runs");
    }
}
