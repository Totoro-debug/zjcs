using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEngine;
using Zjcs.Official.EntityViews;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.MapCharacterEffects;
using Zjcs.Official.MapCharacterExtenders;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.World.NativeTerrain.Common;
using Zjcs.Offline.World.NativeMap14SharedViews;
using Object=UnityEngine.Object;

public static class MapCharacterExtenderChecks
{
    const string Guid="c64390ac36babf04192f7d65b2e40ef1";
    static void Need(bool value,string reason){if(!value)throw new InvalidOperationException("Original character extender: "+reason);}
    static FieldInfo Field(object owner,string name)=>owner.GetType().GetField(name,BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic)??throw new MissingFieldException(name);
    sealed class Handle<T>:IProfessionAssetOperation<T> where T:Object
    {
        public bool IsValid=>true;public int Status=>3;public T Result{get;set;}public int Disposals;
        public event Action<IProfessionAssetOperation<T>> Completed{add{}remove{}}
        public void Dispose(){Disposals++;}
    }
    sealed class Scope:IMapCharacterExtendScene,IMapCharacterExtendPlayer,IMapCharacterExtendMovement,IMapCharacterSlideArea,IProfessionImageResourceLoader
    {
        public IMyMapController MyMeUiCharacter{get;set;}
        public GAction<IMapCharacterExtendMovement> OnMoveStatusUpdate{get;set;}=new GAction<IMapCharacterExtendMovement>();
        public bool IsMoving{get;set;}public bool HaveLock=>true;public bool Sliding=true;
        public bool IsSlideArea(Pos2d position)=>Sliding;
        public GameObject Prefab,Instance;public int Loads;public bool Fail;public readonly List<Handle<GameObject>> Handles=new List<Handle<GameObject>>();
        public IProfessionAssetOperation<T> LoadAssetByGuid<T>(string guid) where T:Object
        {Need(guid==Guid&&typeof(T)==typeof(GameObject),"exact source GUID and asset type");Loads++;var handle=new Handle<GameObject>{Result=Fail?null:Prefab};Handles.Add(handle);return (IProfessionAssetOperation<T>)(object)handle;}
        public IProfessionAssetOperation<T> LoadAsset<T>(string path) where T:Object=>throw new NotSupportedException();
        public IProfessionAssetOperation<T> LoadAssetAsync<T>(string path) where T:Object=>throw new NotSupportedException();
        public IProfessionAssetOperation<T> LoadAssetAsyncByGuid<T>(string path) where T:Object=>throw new NotSupportedException();
        public GameObject Instantiate(GameObject prefab,Transform parent,bool keepWorld)
        {
            Need(prefab==Prefab&&!keepWorld,"source scene injection and parenting flags");Instance=Object.Instantiate(prefab,parent,keepWorld);
            var arrows=Instance.GetComponent<MapCharacterExtendSupporterForSlideArrow>();Need(arrows,"complete native extension script");
            arrows.MapMeCharacterMoveHandler=this;arrows.MapMyCharacterManager=this;arrows.MapEntityLockForSlideAreaHandler=this;return Instance;
        }
    }
    public static IEnumerator Verify(IMyMapController player)
    {
        var prefab=Resources.Load<GameObject>("MapCharacterExtenders/SlideArrow");Need(prefab,"exact recovered sliding-arrow prefab");
        var slot=new GameObject("Isolated source sliding-arrow slot");var scope=new Scope{Prefab=prefab,MyMeUiCharacter=player};
        var asset=new AssetGuidProxy<GameObject>();Field(asset,"mAssetGuid").SetValue(asset,Guid);
        var dictionary=new MonoDictionary<MapCharacterExtendSupporterType,AssetGuidProxy<GameObject>>();dictionary.Add(MapCharacterExtendSupporterType.SlideAreaArrow,asset);
        ECMapCharacterExtendSupporterView Create()
        {var value=new ECMapCharacterExtendSupporterView{ResourceLoader=scope,Scene=scope};Field(value,"mSlot").SetValue(value,slot.transform);Field(value,"mSupporterPrefabDict").SetValue(value,dictionary);return value;}
        var view=Create();Need(view.GetExtenderSupporter(MapCharacterExtendSupporterType.None)==null&&scope.Loads==0,"unconfigured type does not request resources");
        scope.Fail=true;Need(view.GetExtenderSupporter(MapCharacterExtendSupporterType.SlideAreaArrow)==null&&scope.Loads==1&&scope.Handles[0].Disposals==0,"source null-result branch retains original untracked-handle behavior");scope.Fail=false;
        var extender=view.GetExtenderSupporter(MapCharacterExtendSupporterType.SlideAreaArrow);Need(extender!=null&&scope.Loads==2&&ReferenceEquals(extender,view.GetExtenderSupporter(MapCharacterExtendSupporterType.SlideAreaArrow))&&scope.Loads==2,"successful extension is cached by original type");
        Need(scope.Instance.transform.parent==slot.transform&&scope.Instance.transform.localPosition==Vector3.zero&&scope.Instance.transform.localRotation==Quaternion.identity&&scope.Instance.transform.localScale==Vector3.one&&scope.Instance.activeSelf,"original UI reset flags follow injection");
        var arrows=(MapCharacterExtendSupporterForSlideArrow)extender;var directions=(MonoDictionary<Direction,GameObject>)Field(arrows,"mDirGoDict").GetValue(arrows);Need(directions.Count>0&&directions.All(pair=>!pair.Value.activeSelf),"native Awake hides all original directional objects");
        var grid=(NativeMap14SharedViewEntity.GridData)player.MyGridTransform.Component;var original=grid.Original;var before=grid.ReceiverCount;var start=grid.Pos;
        bool Check(bool moving,bool sliding)
        {
            scope.IsMoving=moving;scope.Sliding=sliding;scope.OnMoveStatusUpdate.Invoke(scope);
            bool any=false;foreach(var pair in directions){bool expected=sliding&&MapCharacterExtendMovementFacts.CanStand(player.GridMover,grid.Pos+Pos2d.DirectionGuider(pair.Key))&&!moving;Need(pair.Value.activeSelf==expected,"native direction visibility follows the actual original mover and source gates");any|=expected;}return any;
        }
        scope.MyMeUiCharacter=null;extender.Active();Need(grid.ReceiverCount==before,"absent main controller does not subscribe");scope.MyMeUiCharacter=player;extender.Active();Need(grid.ReceiverCount==before+1,"actual original grid subscription");
        bool visible=Check(false,true);
        if(!visible)
        {
            var property=original.GetType().GetProperty("Pos");var type=property.PropertyType;
            for(int x=-6;x<=6&&!visible;x++)for(int y=-6;y<=6&&!visible;y++)
            {property.SetValue(original,Activator.CreateInstance(type,start.X+x,start.Y+y));visible=Check(false,true);}
        }
        Need(visible,"original map has a standable neighboring arrow");Check(true,true);Check(false,false);Check(false,true);
        var renderers=scope.Instance.GetComponentsInChildren<Renderer>(false);Need(renderers.Length>0,"native directional renderers are active");
        Bounds bounds=renderers[0].bounds;foreach(var renderer in renderers){bounds.Encapsulate(renderer.bounds);foreach(var material in renderer.sharedMaterials)Need(material&&material.shader&&material.shader.isSupported&&material.shader.name!="Hidden/InternalErrorShader","original native arrow material is supported");}
        var cameraObject=new GameObject("Original arrow render check");var camera=cameraObject.AddComponent<Camera>();camera.orthographic=true;camera.orthographicSize=Mathf.Max(.25f,Mathf.Max(bounds.extents.x,bounds.extents.y)*1.25f);camera.transform.position=new Vector3(bounds.center.x,bounds.center.y,bounds.center.z-10);camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=Color.black;var rt=new RenderTexture(256,256,24);camera.targetTexture=rt;yield return null;camera.Render();
        var previous=RenderTexture.active;RenderTexture.active=rt;var image=new Texture2D(256,256,TextureFormat.RGB24,false);image.ReadPixels(new Rect(0,0,256,256),0,0);image.Apply();RenderTexture.active=previous;Need(image.GetPixels32().Count(p=>p.r>10||p.g>10||p.b>10)>20,"actual original arrow image renders");File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"map-character-native-arrows.png"),image.EncodeToPNG());
        camera.targetTexture=null;rt.Release();Object.Destroy(rt);Object.Destroy(image);Object.Destroy(cameraObject);
        var current=grid.Pos;var positionProperty=original.GetType().GetProperty("Pos");var positionType=positionProperty.PropertyType;
        scope.Sliding=false;positionProperty.SetValue(original,Activator.CreateInstance(positionType,current.X+1,current.Y));Need(directions.All(pair=>!pair.Value.activeSelf),"actual original grid event refreshes arrows without a movement notification");
        scope.Sliding=true;positionProperty.SetValue(original,Activator.CreateInstance(positionType,current.X,current.Y));Need(directions.Any(pair=>pair.Value.activeSelf),"restored original grid event shows standable directions");
        extender.Deactive();Need(grid.ReceiverCount==before&&directions.All(pair=>!pair.Value.activeSelf),"source deactivation releases grid receiver and hides objects");scope.Sliding=true;scope.OnMoveStatusUpdate.Invoke(scope);Need(directions.All(pair=>!pair.Value.activeSelf),"released movement subscription cannot reactivate arrows");
        original.GetType().GetProperty("Pos").SetValue(original,Activator.CreateInstance(original.GetType().GetProperty("Pos").PropertyType,start.X,start.Y));
        ((IECView)view).Unload();Need(scope.Handles[1].Disposals==1&&scope.Handles[0].Disposals==0&&scope.Instance,"source unload disposes retained leases and leaves instance lifetime with its owning hierarchy");
        var next=view.GetExtenderSupporter(MapCharacterExtendSupporterType.SlideAreaArrow);Need(next!=null&&!ReferenceEquals(next,extender)&&scope.Loads==3,"source unload resets type cache and disposable storage");((IECView)view).Unload();Need(scope.Handles[2].Disposals==1,"reloaded lease releases once");Object.Destroy(slot);yield return null;
        Debug.Log("MAP_CHARACTER_EXTENDER_CHECKS_PASSED");
    }
}
