using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;
using TMPro;
using Zjcs.Official.CharacterHonorPlayables;
using Zjcs.Official.EntityViewPlayables;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.StoryAttachment;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.StorySourceFade;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldPlayerInput;
using Zjcs.Official.WorldUI;
using Zjcs.Offline.World.MainlineStoryPlayables;
using Zjcs.Offline.World.NativeCharacterAppearPlayables;
using Zjcs.Offline.World.NativeCharacterHonorPlayables;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Offline.World.NativeMap14SharedViews;
using Zjcs.Offline.World.NativeChatEmoji;
using Zjcs.Offline.ProfessionUI;
using Object=UnityEngine.Object;

// Programmatic fixture authoring initializes the serialized lists immediately
// after AddComponent. Suppress only the Editor validation callback that assumes
// those authoring fields have already been deserialized from a native prefab.
public sealed class HonorSpriteRendererListProbe:SpriteRendererList
{
    private void OnValidate(){}
}

public static class CharacterHonorPlayableChecks
{
    [Serializable]class Registry{public string Manifest;public Entry[] Entries;}
    [Serializable]class Entry{public string OriginalGuid,Resource;public int TitleId;}
    [Serializable]class TextData{public TextEntry[] texts;}
    [Serializable]class TextEntry{public string key,text;}
    static void Need(bool value,string reason){if(!value)throw new InvalidOperationException("Original character honor: "+reason);}
    static object Get(object owner,string name)=>NativeMap14SharedPrefabs.Get(owner,name);
    static void Field(object owner,string name,object value)
    {for(var type=owner.GetType();type!=null;type=type.BaseType){var f=type.GetField(name,BindingFlags.Instance|BindingFlags.NonPublic|BindingFlags.Public);if(f!=null){f.SetValue(owner,value);return;}}throw new MissingFieldException(name);}
    sealed class Handle<T>:IProfessionAssetOperation<T> where T:Object
    {
        public T Result{get;set;}public int Disposals;public bool IsValid=>Disposals==0;public int Status=>Result?3:4;
        public event Action<IProfessionAssetOperation<T>> Completed{add{value?.Invoke(this);}remove{}}
        public void Dispose(){Disposals++;}
    }
    sealed class Support:IHonorTitleState,IProfessionImageResourceLoader,IECPlayableSupporter,IServiceProvider,IProfessionSoundHost
    {
        public NativeCharacterHonorState Native;public NativeMap14SharedViewEntity View;public ECHonorTitlePlayableProviderView Provider;public Registry Registry;public MainlineStoryPlayableScope Scope;
        public GameObject Source{get;set;}public IEntityFadeAnimationSupporter EntityFadeAnimationSupporter{get;set;}public bool IsNewEntity=>false;public IClientVisibilitySupporter ClientVisibilitySupporter=>null;public ECViewEntityData EcEntity=>View;
        public int Loads,Plays,Sounds;public MyPlayable Last;public Handle<GameObject> LastHandle;public CancellationToken LastToken;public bool Delay;public UniTaskCompletionSource<IHonorTitleLiteInfo> Completion;
        public long MainPlayerId=>Native.MainPlayerId;public int WorldFastTransferActionId=>Native.WorldFastTransferActionId;
        public int ActionClassId(ActionAgentActionData action)=>Native.ActionClassId(action);
        public IHonorTitleCancellation CreateCancellation()=>Native.CreateCancellation();
        public IMapActorInputTarget GetTargetData(CharacterComponentData character)=>Native.GetTargetData(character);
        public UniTask<IHonorTitleLiteInfo> GetLiteInfo(IMapActorInputTarget target,CancellationToken cancellationToken)
        {LastToken=cancellationToken;if(!Delay)return Native.GetLiteInfo(target,cancellationToken);Completion=new UniTaskCompletionSource<IHonorTitleLiteInfo>();cancellationToken.Register(()=>Completion.TrySetCanceled(cancellationToken));return Completion.Task;}
        public IProfessionAssetOperation<T> LoadAssetByGuid<T>(string guid) where T:Object
        {Need(typeof(T)==typeof(GameObject),"original title resource type");var entry=Registry.Entries.Single(e=>e.OriginalGuid==guid);Loads++;LastHandle=new Handle<GameObject>{Result=Resources.Load<GameObject>(entry.Resource)};Need(LastHandle.Result,"exact original GUID maps to its local prefab");return (IProfessionAssetOperation<T>)(object)LastHandle;}
        public IProfessionAssetOperation<T> LoadAsset<T>(string path) where T:Object=>throw new NotSupportedException(path);
        public IProfessionAssetOperation<T> LoadAssetAsync<T>(string path) where T:Object=>throw new NotSupportedException(path);
        public IProfessionAssetOperation<T> LoadAssetAsyncByGuid<T>(string path) where T:Object=>throw new NotSupportedException(path);
        public T GetComponent<T>()=>View.GetComponent<T>();
        public T GetECView<T>() where T:ECViewBase=>Provider as T??throw new NotSupportedException(typeof(T).Name);
        public MyPlayable PlayPlayable(GameObject prefab,GameObject source,GameObject target)
        {Need(source==Source&&target==Source,"source and target remain the same actual owner");Plays++;return Last=Scope.Play(prefab,source,target);}
        public object GetService(Type type)=>type==typeof(IHonorTitleState)?this:null;
        public uint PostEvent(uint id,GameObject emitter){Need(id!=0&&emitter,"original sound binding");return (uint)++Sounds;}
    }
    public static IEnumerator Verify(MainlineSharedWorld world,NativeMap14SharedViewEntity view)
    {
        var native=new NativeCharacterHonorState(world.Assemblies);var appearance=new NativeCharacterAppearBindings(world.Assemblies,()=>new Zjcs.Official.World.Map13EntityFadeHandlers.Map13LoadingPanelState());appearance.Bind(view);
        {var cancellation=native.CreateCancellation();Need(cancellation.Token.CanBeCanceled&&!cancellation.Token.IsCancellationRequested,"original R3 SDK cancellation object");var token=cancellation.Token;cancellation.Dispose();Need(token.IsCancellationRequested,"original SDK disposal cancels token");}
        var config=Resources.Load<HonorTitlePlayableConfig>("MapCharacterHonors/Config");var registry=JsonUtility.FromJson<Registry>(Resources.Load<TextAsset>("MapCharacterHonors/registry").text);Need(config&&!string.IsNullOrEmpty(registry.Manifest)&&config.HonorTitlePlayables.Count==registry.Entries.Length,"complete original config and registry agree");
        foreach(var entry in registry.Entries){Need(config.HonorTitlePlayables.TryGetValue(entry.TitleId,out var guid)&&guid.AssetGuid==entry.OriginalGuid,"original title/config GUID");var prefab=Resources.Load<GameObject>(entry.Resource);Need(prefab&&prefab.GetComponentsInChildren<Transform>(true).All(t=>t.GetComponents<Component>().All(c=>c)),"complete native title hierarchy and scripts: "+entry.TitleId);}
        var player=world.Assemblies.Shared.GetType("MeManager",true).GetProperty("MainPlayer").GetValue(null);var raw=(IDictionary)Get(Get(Get(player,"AppearanceData"),"RawData"),"HonorItemDict");var key=Enum.ToObject(world.Assemblies.CommonType("HonorType"),(int)HonorType.Title);bool had=raw.Contains(key);object old=had?raw[key]:null;
        var source=new GameObject("Original honor-title contract owner");source.SetActive(false);var bone=new GameObject("HonorTitleSlot");bone.transform.SetParent(source.transform,false);var attach=source.AddComponent<AttachAgent>();attach.myBoneNameList.Add("HonorTitleSlot");attach.myBoneList.Add(bone.transform);attach.Init();
        var fades=source.AddComponent<HonorSpriteRendererListProbe>();fades.mySpriteList=new List<SpriteRenderer>();fades.FadeInCompleteActiveGO=new List<GameObject>();Field(fades,"mFordingSpriteList",new List<FordingSpriteRenderer>());
        var fontCatalog=Resources.Load<NativeChatEmojiAssetCatalog>("ChatEmoji/Assets");Need(fontCatalog&&fontCatalog.FontConfig&&fontCatalog.Resources,"shared original font configuration and resources");var fontResources=new OfflineProfessionImageResourceLoader(fontCatalog.Resources);var fonts=new FontAssetFontService(fontResources,fontCatalog.FontConfig.Deserialize);var labels=JsonUtility.FromJson<TextData>(Resources.Load<TextAsset>("MapCharacterHonors/texts").text).texts.ToDictionary(e=>e.key,e=>e.text);
        var scope=MainlineStoryPlayableScope.AttachTo(source);scope.Inject=new NativeCharacterHonorPresentation(fonts,fontResources,keyValue=>keyValue=="{0}"?keyValue:labels[keyValue]).BindTree;var support=new Support{Native=native,View=view,Registry=registry,Source=source,Scope=scope,EntityFadeAnimationSupporter=new EntityFadeAnimationSupporter(fades)};var provider=new ECHonorTitlePlayableProviderView{State=support,ResourceLoader=support,HonorTitlePlayableConfig=config};support.Provider=provider;int loaded=0;provider.OnPlayableAssetLoaded+=()=>loaded++;
        var priorSound=OfficialWwiseEvent.Host;OfficialWwiseEvent.Host=support;var handler=new ECCharacterHonorTitlePlayableHandler();
        try
        {
            raw.Remove(key);((IECView)provider).Load(view,false);Need(!provider.IsLoaded&&loaded==0&&support.Loads==0,"original no-title branch emits no loaded event or resource request");var token=support.LastToken;((IECView)provider).Unload();Need(token.IsCancellationRequested,"unload disposes original cancellation even without a title");
            raw[key]=int.MaxValue;((IECView)provider).Load(view,false);Need(!provider.IsLoaded&&loaded==0&&support.Loads==0,"unconfigured worn title emits no fallback");((IECView)provider).Unload();
            raw[key]=registry.Entries[0].TitleId;support.Delay=true;((IECView)provider).Load(view,false);token=support.LastToken;Need(!provider.IsLoaded&&!token.IsCancellationRequested,"original async machine awaits player data");((IECView)provider).Unload();yield return null;Need(token.IsCancellationRequested&&support.Loads==0&&loaded==0,"cancelled original await cannot publish a late title");support.Delay=false;
            ((IECView)provider).Load(view,false);Need(provider.IsLoaded&&loaded==1&&support.Loads==1,"actual local worn title resolves the exact native effect");fades.ImmediateFadeOut(hasEvent:false);handler.Init(support,support);source.SetActive(true);fades.ImmediateFadeIn();Need(support.Plays==1&&support.Last,"actual original fade callback starts the main player's native title");handler.FadeInCompleted();Need(support.Plays==1,"entry title gate is consumed once");
            var cameraObject=new GameObject("Original title effect camera");var camera=cameraObject.AddComponent<Camera>();camera.orthographic=true;camera.orthographicSize=3;camera.transform.position=new Vector3(0,1,-10);camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=Color.black;var rt=new RenderTexture(256,256,24);camera.targetTexture=rt;
            bool captured=false,captionSeen=false;int best=20;float until=Time.realtimeSinceStartup+2;
            while(Time.realtimeSinceStartup<until){yield return null;foreach(var renderer in source.GetComponentsInChildren<Renderer>(true))if(renderer.enabled&&renderer.gameObject.activeInHierarchy)foreach(var material in renderer.sharedMaterials)Need(material&&material.shader&&material.shader.isSupported&&material.shader.name!="Hidden/InternalErrorShader","native title material support: "+renderer.name+" / "+material+" / "+material?.shader+" / "+material?.shader?.isSupported);camera.Render();foreach(var caption in source.GetComponentsInChildren<WorldMultiLanguageText>(false)){var text=caption.GetComponent<TMP_Text>();Need(caption.Text==labels[caption.myKey],"original localized title text");if(text.textInfo.characterInfo.Take(text.textInfo.characterCount).Any(c=>c.isVisible&&c.color.a>0))captionSeen=true;}var previous=RenderTexture.active;RenderTexture.active=rt;var image=new Texture2D(256,256,TextureFormat.RGB24,false);image.ReadPixels(new Rect(0,0,256,256),0,0);image.Apply();RenderTexture.active=previous;int pixels=image.GetPixels32().Count(p=>p.r>10||p.g>10||p.b>10);if(pixels>best){best=pixels;captured=true;File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"character-native-honor.png"),image.EncodeToPNG());}Object.Destroy(image);}
            Need(captured&&captionSeen,"actual original title effect and localized text geometry render");camera.targetTexture=null;rt.Release();Object.Destroy(rt);Object.Destroy(cameraObject);
            var rawAgent=view.GetComponent<ActionAgentComponentData>().Original;var start=Get(rawAgent,"StartEvent");var end=Get(rawAgent,"EndEvent");
            object Action(int id){var entity=Activator.CreateInstance(world.Assemblies.CommonType("EcEntity"));Field(entity,"ClassId",id);var action=Activator.CreateInstance(world.Assemblies.CommonType("ActionComponent"));entity.GetType().GetMethod("AddComponent",new[]{world.Assemblies.CommonType("EcComponent")}).Invoke(entity,new[]{action});Field(action,"mActionType",Enum.ToObject(world.Assemblies.CommonType("ActionType"),(int)ActionType.WorldTransfer));return action;}
            void Fire(object events,object action)=>events.GetType().GetMethod("FireEvent").Invoke(events,new[]{rawAgent,action});
            var ordinary=Action(unchecked(native.WorldFastTransferActionId+1));var fast=Action(native.WorldFastTransferActionId);int plays=support.Plays;Fire(end,fast);Need(support.Plays==plays,"original fast-transfer end does not replay");Fire(end,ordinary);Need(support.Plays==plays+1,"ordinary original transfer end replays title");Fire(start,fast);Need(support.Last&&support.Last.myStatus!=MyPlayable.PlayableStatus.Stop,"fast-transfer start keeps native title");Fire(start,ordinary);until=Time.realtimeSinceStartup+3;while(support.Last&&support.Last.myStatus!=MyPlayable.PlayableStatus.Stop&&Time.realtimeSinceStartup<until)yield return null;Need(!support.Last||support.Last.myStatus==MyPlayable.PlayableStatus.Stop,"ordinary transfer start completes the original deferred stop");
            Fire(end,ordinary);fades.ImmediateFadeOut();until=Time.realtimeSinceStartup+3;while(support.Last&&support.Last.myStatus!=MyPlayable.PlayableStatus.Stop&&Time.realtimeSinceStartup<until)yield return null;Need(!support.Last||support.Last.myStatus==MyPlayable.PlayableStatus.Stop,"original fade-out-start completes the deferred stop");handler.Release();plays=support.Plays;Fire(end,ordinary);Need(support.Plays==plays,"released source handler receives no action events");var handle=support.LastHandle;((IECView)provider).Unload();Need(handle.Disposals==1&&!provider.IsLoaded,"source unload releases native asset lease and clears playable");
            Debug.Log("CHARACTER_HONOR_PLAYABLE_CHECKS_PASSED");
        }
        finally{OfficialWwiseEvent.Host=priorSound;((IECView)provider).Unload();if(had)raw[key]=old;else raw.Remove(key);scope.Dispose();Object.Destroy(source);}
        yield return null;
    }
}
