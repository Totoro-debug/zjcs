using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Threading;
using GConfig;
using UnityEngine;
using Zjcs.Official.EntityViews;
using Zjcs.Official.MapCharacterWaiting;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StorySourceFade;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Offline.World.NativeMap14SharedViews;
using Zjcs.Offline.World.NativeMapCharacterWaiting;
using Object=UnityEngine.Object;

public static class MapCharacterWaitingChecks
{
    [Serializable]sealed class Row {public int ActionId;public string SubResourcePath;}
    [Serializable]sealed class Data {public string Manifest="911_156995";public Row[] Rows;}
    static void Need(bool value,string reason){if(!value)throw new InvalidOperationException("Original character waiting icon: "+reason);}
    static object Get(object owner,string name)
    {for(var t=owner.GetType();t!=null;t=t.BaseType){var f=t.GetField(name,BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.DeclaredOnly);if(f!=null)return f.GetValue(owner);}return NativeMap14SharedPrefabs.Get(owner,name);}
    static void Field(object owner,string name,object value)=>owner.GetType().GetField(name,BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic).SetValue(owner,value);
    // Synthetic notifications exercise the original view; these are not game group state.
    sealed class Group:IMapCharacterActionWaitingState
    {
        public bool Waiting;public int ActionId;public long PlayerId;Action update;
        public int Listeners=>update?.GetInvocationList().Length??0;
        public event Action OnWaitingStartStateUpdated{add=>update+=value;remove=>update-=value;}
        public bool ShouldShowLeaderWaitingIcon(long id){Need(id==PlayerId,"actual source player identity");return Waiting;}
        public bool TryGetLeaderWaitingActionId(long id,out int action){Need(id==PlayerId,"action lookup keeps source identity");action=ActionId;return Waiting;}
        public void Raise()=>update?.Invoke();
    }
    sealed class Handle<T>:IProfessionAssetOperation<T>where T:Object
    {
        public IProfessionAssetOperation<T> Inner;public int Disposals;
        public bool IsValid=>Inner.IsValid;public int Status=>Inner.Status;public T Result=>Inner.Result;
        public event Action<IProfessionAssetOperation<T>> Completed{add=>value(this);remove{}}
        public void Dispose(){Disposals++;Need(Disposals==1,"each resource lease disposed once");Inner.Dispose();}
    }
    sealed class Loader:IProfessionImageResourceLoader
    {
        public IProfessionImageResourceLoader Inner;public int PrefabLoads,SpriteLoads,Released;
        public readonly List<Func<bool>> Disposals=new List<Func<bool>>();
        public IProfessionAssetOperation<T> LoadAsset<T>(string path)where T:Object
        {Need(typeof(T)==typeof(Sprite),"original action subresource type");SpriteLoads++;return Track(Inner.LoadAsset<T>(path));}
        public IProfessionAssetOperation<T> LoadAssetByGuid<T>(string guid)where T:Object
        {Need(typeof(T)==typeof(GameObject)&&guid=="647a61b3bb9b51f4ca57e792b8365bf2","exact native waiting prefab GUID");PrefabLoads++;return Track(Inner.LoadAssetByGuid<T>(guid));}
        IProfessionAssetOperation<T> Track<T>(IProfessionAssetOperation<T> value)where T:Object
        {var h=new Handle<T>{Inner=value};Disposals.Add(()=>h.Disposals==1);return h;}
        public IProfessionAssetOperation<T> LoadAssetAsync<T>(string path)where T:Object=>throw new NotSupportedException(path);
        public IProfessionAssetOperation<T> LoadAssetAsyncByGuid<T>(string path)where T:Object=>throw new NotSupportedException(path);
    }
    sealed class Bridge:IECViewBridge
    {
        public GameObject GameObject{get;set;}public IServiceProvider ServiceProvider=>null;public CancellationToken DestroyCancellationToken=>default;
        public IClientVisibilitySupporter ClientVisibilitySupporter=>null;public IEntityFadeAnimationBridge EntityFadeAnimationBridge=>null;
        T IECViewBridge.GetView<T>()=>default;public long StartCoroutine(IEnumerator value)=>throw new NotSupportedException();public void StopCoroutine(long value)=>throw new NotSupportedException();
    }
    public static IEnumerator Verify(MainlineSharedWorld world,NativeMap14SharedViewEntity entity)
    {
        var shared=world.Assemblies;var parsers=shared.Shared.GetType("Parsers",true).GetField("Instance").GetValue(null);var manager=(ConfigManager)Get(parsers,"mManager");
        var loaderBefore=manager.FileLoader;var factoryBefore=GConfig.FileLoader.sFileLoader;var pathBefore=manager.PathTransformFunc;
        NativeMapCharacterWaitingConfiguration.Load(shared,manager);
        Need(ReferenceEquals(manager.FileLoader,loaderBefore)&&ReferenceEquals(GConfig.FileLoader.sFileLoader,factoryBefore)&&ReferenceEquals(manager.PathTransformFunc,pathBefore),"raw parser loading restores shared configuration services");
        var parser=parsers.GetType().GetProperty("ChatActionInfoParser").GetValue(parsers);
        var original=(IDictionary)Get(parser,"mMapCharActionIdToActionInfo");Need(original.Count>0,"original parser selected action entries");
        var services=new NativeMapCharacterWaitingServices(shared,tree=>Need(!tree.activeInHierarchy,"native service injection precedes activation"));
        var rows=new List<Row>();
        foreach(DictionaryEntry entry in original)
        {int id=(int)entry.Key;Need(services.TryGetByMapCharActionId(id,out var info)&&info.SubResourcePath==(string)Get(entry.Value,"SubResourcePath"),"unchanged original parser lookup "+id);rows.Add(new Row{ActionId=id,SubResourcePath=info.SubResourcePath});}
        Need(!services.TryGetByMapCharActionId(int.MaxValue,out var absent)&&absent==null,"original absent action lookup");
        var work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");File.WriteAllText(Path.Combine(work,"map-character-waiting-config.json"),JsonUtility.ToJson(new Data{Rows=rows.OrderBy(r=>r.ActionId).ToArray()},true));
        Debug.Log("MAP_CHARACTER_WAITING_CONFIG_PASSED rows="+rows.Count);
        if(Environment.GetEnvironmentVariable("ZJCS_WAITING_CONFIG_ONLY")=="1")yield break;
        var catalog=Resources.Load<OfflineProfessionImageCatalog>("MapCharacterWaiting/Resources");Need(catalog,"complete native waiting-icon catalog");
        var resources=new OfflineProfessionImageResourceLoader(catalog);var loader=new Loader{Inner=resources};var group=new Group{PlayerId=731};
        var source=new GameObject("Original waiting-icon view source");source.SetActive(false);var slot=new GameObject("Original waiting-icon slot");slot.transform.SetParent(source.transform,false);
        var view=new ECMapCharacterActionWaitingIconView{ResourceLoader=loader,MapCharacterActionGroupHandle=group,Actions=services,Scene=services};
        Field(view,"mSlot",slot.transform);var proxy=new AssetGuidProxy<GameObject>();Field(proxy,"mAssetGuid","647a61b3bb9b51f4ca57e792b8365bf2");Field(view,"mWaitingIconPrefabGuidProxy",proxy);
        ((IECView)view).Init(new Bridge{GameObject=source});((IECView)view).Load(entity,false);
        Need(group.Listeners==1&&loader.PrefabLoads==0&&slot.transform.childCount==0,"nonwaiting original state subscribes without loading");
        source.SetActive(true);group.Waiting=true;group.ActionId=0;group.Raise();
        var instance=(GameObject)Get(view,"mInstance");var renderer=(SpriteRenderer)Get(view,"mIconSpriteRenderer");Need(instance&&renderer&&renderer.sprite,"native waiting hierarchy and default sprite");var common=renderer.sprite;
        using(var handle=resources.LoadAssetByGuid<GameObject>("647a61b3bb9b51f4ca57e792b8365bf2"))
        {var prefab=handle.Result;Need(instance.transform.localPosition==prefab.transform.localPosition&&instance.transform.localRotation==prefab.transform.localRotation&&instance.transform.localScale==prefab.transform.localScale,"AutoActive preserves native local transform");}
        foreach(var row in rows.Where(r=>!string.IsNullOrEmpty(r.SubResourcePath)))
        {
            group.ActionId=row.ActionId;group.Raise();Need(Get(view,"mInstance")==instance,"action change reuses same original waiting instance");
            using(var handle=resources.LoadAsset<Sprite>("Assets/Image/"+row.SubResourcePath))Need(handle.Result&&renderer.sprite==handle.Result,"exact original action sprite "+row.ActionId);
            int loads=loader.SpriteLoads;group.Raise();Need(loader.SpriteLoads==loads,"repeated action ID does not reload sprite");
        }
        group.ActionId=int.MaxValue;group.Raise();Need(renderer.sprite==common,"missing action restores common original sprite");
        var cameraObject=new GameObject("Native waiting-icon render camera");var camera=cameraObject.AddComponent<Camera>();camera.orthographic=true;camera.orthographicSize=1;camera.transform.position=renderer.bounds.center+new Vector3(0,0,-10);camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=Color.black;var rt=new RenderTexture(256,256,24);camera.targetTexture=rt;
        yield return null;camera.Render();var previous=RenderTexture.active;RenderTexture.active=rt;var image=new Texture2D(256,256,TextureFormat.RGB24,false);image.ReadPixels(new Rect(0,0,256,256),0,0);image.Apply();RenderTexture.active=previous;
        Need(image.GetPixels32().Count(p=>p.r>10||p.g>10||p.b>10)>20,"actual native waiting icon renders");File.WriteAllBytes(Path.Combine(work,"map-character-waiting.png"),image.EncodeToPNG());Object.Destroy(image);camera.targetTexture=null;rt.Release();Object.Destroy(rt);Object.Destroy(cameraObject);
        group.Waiting=false;group.Raise();Need(Get(view,"mInstance")==null&&loader.Disposals.All(f=>f()),"stop waiting clears original instance and all handles");yield return null;
        Need(slot.transform.childCount==0,"destroyed original waiting hierarchy");group.Waiting=true;group.ActionId=rows.First(r=>!string.IsNullOrEmpty(r.SubResourcePath)).ActionId;group.Raise();Need(loader.PrefabLoads==2,"waiting resumes with fresh original resource lease");
        ((IECView)view).Unload();Need(group.Listeners==0&&loader.Disposals.All(f=>f())&&Get(view,"mMapCharacter")==null,"unload removes state listener and releases resources");int finalLoads=loader.PrefabLoads;group.Raise();Need(loader.PrefabLoads==finalLoads,"unloaded view receives no group updates");
        Object.Destroy(source);yield return null;Debug.Log("MAP_CHARACTER_WAITING_NATIVE_PASSED");
    }
}
