using System;
using System.Collections;
using System.Collections.Generic;
using System.Reflection;
using UnityEngine;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityMapViews;
using Zjcs.Official.CombatAppearance;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.MapCharacterEffects;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.StoryPlayableManager;
using Zjcs.Official.StorySourceFade;
using Zjcs.Official.World.NativeTerrain.Common;
using Zjcs.Offline.World.MainlineStoryPlayables;
using Object = UnityEngine.Object;

public sealed class MapCharacterEffectLoop : MyPlayable
{
    public override float GetDuration() => float.PositiveInfinity;
}
public sealed class MapCharacterEffectController : MonoBehaviour, IMyMapController
{
    public ECWorldMapCharacterView View;
    public Vector3 WorldPos => View.WorldPos;
    public MoveAgent MoveAgent => View.MoveAgent;
    public GameObject GameObject => gameObject;
    public IMapCharacter MapCharacter => View.MapCharacter;
    public Pos2d GridPos => View.GridPos;
    public MyEntity MyEntity => View.MyEntity;
    public GridMoverComponentData GridMover => View.GridMover;
    public ActionAgentComponentData ActionAgentComponent => View.ActionAgentComponent;
    public MyGridTransform MyGridTransform => View.MyGridTransform;
    public MyMapRegionStatus MyMapRegionStatus => View.MyMapRegionStatus;
    public IMapCharacterIcon MyIcon => View.MyIcon;
    public MyMapCharacterStatusType GetStatusType() => View.GetStatusType();
    public void TeamMemberPlayerStatusUpdate() => View.TeamMemberPlayerStatusUpdate();
    public void SetModelShowOrder(int order) => View.SetModelShowOrder(order);
    public void StartOnlyClientMove(MyMapCharacterStatusType type) => View.StartOnlyClientMove(type);
    public void EndOnlyClientMove() => View.EndOnlyClientMove();
}
public static class MapCharacterEffectChecks
{
    static void Need(bool result, string reason) { if (!result) throw new InvalidOperationException(reason); }
    static FieldInfo Find(object owner, string name)
    {
        for (var type = owner.GetType(); type != null; type = type.BaseType)
        { var field = type.GetField(name, BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.DeclaredOnly); if (field != null) return field; }
        throw new MissingFieldException(owner.GetType().FullName, name);
    }
    static void Set(object owner, string name, object value) => Find(owner, name).SetValue(owner, value);
    static object Get(object owner, string name) => Find(owner, name).GetValue(owner);
    static object Call(object owner, string name, params object[] args) => owner.GetType().GetMethod(name,
        BindingFlags.Instance | BindingFlags.NonPublic | BindingFlags.Public).Invoke(owner, args);
    static AssetGuidProxy<GameObject> Guid(string value) { var proxy = new AssetGuidProxy<GameObject>(); Set(proxy, "mAssetGuid", value); return proxy; }
    public static IEnumerator Verify()
    {
        var root = new GameObject("Isolated original character effect checks");
        var inactive = new GameObject("Inactive injected source actor"); inactive.SetActive(false); inactive.transform.SetParent(root.transform, false);
        var entity = inactive.AddComponent<MyEntity>();
        var scope = MainlineStoryPlayableScope.AttachTo(root);
        var prefab = new GameObject("Playable routing fixture only"); prefab.SetActive(false); prefab.transform.SetParent(root.transform, false);
        var loop = prefab.AddComponent<MapCharacterEffectLoop>();
        loop.myTriggerList = new List<MyPlayableTriggerTimeCfg>(); loop.myFadeoutTrigerList = new List<MyPlayableTrigger>(); loop.myEndTrigerList = new List<MyPlayableTrigger>();
        var alternate = Object.Instantiate(prefab, root.transform); alternate.name = "Other routing fixture";
        var provider = new MoveEffectProviderForMoveType(); Set(provider, "mStatusType", MyMapCharacterStatusType.Normal);
        var types = new MonoDictionary<MapMoveType, GameObject>(); types.Add(MapMoveType.Normal, prefab); types.Add(MapMoveType.Slide, alternate);
        Set(provider, "mMoveTypeEffectDict", types);
        var fallback = new MoveEffectProviderDefault(); Set(fallback, "mStatusType", MyMapCharacterStatusType.Die); Set(fallback, "mEffect", alternate);
        Need(provider.GetEffect(MapMoveType.Normal) == prefab && provider.GetEffect(MapMoveType.Slide) == alternate
            && provider.GetEffect((MapMoveType)999) == null && fallback.GetEffect((MapMoveType)999) == alternate, "Source move providers retain exact-key and default semantics");
        var view = new ECWorldMapCharacterView(); view.StartOnlyClientMove(MyMapCharacterStatusType.Normal);
        inactive.AddComponent<MapCharacterEffectController>().View = view;
        var visibility = new Visibility(); entity.SetClientVisibilitySupporter(visibility);
        var effects = inactive.AddComponent<MapCharacterMoveEffectSupport>();
        Set(effects, "mMoveEffectProviders", new IMoveEffectProvider[] { null, provider, fallback });
        Call(effects, "Awake"); Set(effects, "mMyMapCharacter", view);
        effects.MyPlayableManager = scope.Manager;
        for (int round = 0; round < 2; round++)
        {
            Call(effects, "OnEnable"); entity.StartPostEvent.FireEvent(entity);
            Need(visibility.Count == 1, "Enable and original start-post do not duplicate visibility subscription");
            effects.PlayEffect(MapMoveType.Normal); var first = (MyPlayable)Get(effects, "mMyRunPlayable");
            Need(first && first.Prefab == prefab && first.mySource == inactive && first.myTarget == inactive, "Actual original manager receives selected prefab and actor identities");
            visibility.Show(false); Need(ReferenceEquals(Get(effects, "mMyRunPlayable"), first), "Hidden source does not replay");
            visibility.Show(true); var replay = (MyPlayable)Get(effects, "mMyRunPlayable");
            Need(replay && !ReferenceEquals(first, replay) && replay.Prefab == prefab, "Visible source replays its last moving effect");
            effects.PlayEffect(MapMoveType.Slide); Need(((MyPlayable)Get(effects, "mMyRunPlayable")).Prefab == alternate, "Slide selects exact source provider entry");
            view.StartOnlyClientMove(MyMapCharacterStatusType.Die); effects.PlayEffect(MapMoveType.Normal);
            Need(((MyPlayable)Get(effects, "mMyRunPlayable")).Prefab == alternate, "Source character status selects default provider");
            effects.StopEffect(); Need(Get(effects, "mMyRunPlayable") == null, "Stop clears original running reference");
            entity.RemovePreEvent.FireEvent(entity); Need(visibility.Count == 0, "Original remove-pre releases visibility");
            Call(effects, "OnDisable"); view.StartOnlyClientMove(MyMapCharacterStatusType.Normal);
            yield return null;
        }
        // Preserve the source's last-provider-wins map construction.
        var duplicate = new MoveEffectProviderDefault(); Set(duplicate, "mStatusType", MyMapCharacterStatusType.Normal); Set(duplicate, "mEffect", alternate);
        Set(effects, "mMoveEffectProviders", new IMoveEffectProvider[] { provider, duplicate }); Call(effects, "BuildProviderMap");
        Need((GameObject)Call(effects, "GetMoveEffectSub", MyMapCharacterStatusType.Normal, MapMoveType.Normal) == alternate, "Original duplicate provider overwrite order");
        var config = ScriptableObject.CreateInstance<TerrainStepEffectConfig>();
        var entries = new MonoDictionary<int, TerrainStepEffectConfig.EffectData>();
        entries.Add(7, new TerrainStepEffectConfig.EffectData { VerticalEffect = Guid("vertical"), HorizonalEffect = Guid("horizontal") });
        entries.Add(8, new TerrainStepEffectConfig.EffectData { VerticalEffect = Guid("vertical"), HorizonalEffect = Guid("horizontal") });
        entries.Add(9, null); Set(config, "mEffects", entries);
        var loader = new Loader(prefab, alternate);
        Need(config.GetEffect(loader, 7, Vector2.up) == prefab && config.GetEffect(loader, 7, Vector2.down) == prefab
            && config.GetEffect(loader, 7, Vector2.right) == alternate && config.GetEffect(loader, 8, Vector2.one) == alternate
            && loader.Loads == 2, "Vertical exact vectors, other directions and shared GUID caching");
        Need(config.GetEffect(null, 7, Vector2.up) == null && config.GetEffect(loader, 9, Vector2.up) == null
            && config.GetEffect(loader, 999, Vector2.up) == null, "Original null loader/missing config branches");
        var terrain = inactive.AddComponent<TerrainStepEffect>(); terrain.Config = config; terrain.ResourceLoader = loader;
        terrain.MyPlayableManager = scope.Manager;
        var map = new Map(); terrain.MyContainerHandler = map; terrain.MapEntityLockForSlideAreaHandler = map;
        var keys = new MonoDictionary<GroundType, int>(); keys.Add(GroundType.Shallow, 7); keys.Add(GroundType.IgnoreKey, 8); Set(terrain, "mEffectKeys", keys);
        Need((GameObject)Call(terrain, "GetEffect", GroundType.Shallow, Vector2.up) == prefab
            && (GameObject)Call(terrain, "GetEffect", GroundType.Water, Vector2.one) == alternate, "Original terrain and IgnoreKey selection");
        var over = new Override(); over.EffectKeys.Add(GroundType.Shallow, 999); terrain.SetEffectKeysOverride(over);
        Need(Call(terrain, "GetEffect", GroundType.Shallow, Vector2.up) == null, "Override retains missing key behavior");
        terrain.ClearEffectKeysOverride(new Override()); Need(Call(terrain, "GetEffect", GroundType.Shallow, Vector2.up) == null, "Foreign override cannot clear owner");
        terrain.ClearEffectKeysOverride(over); Need((GameObject)Call(terrain, "GetEffect", GroundType.Shallow, Vector2.up) == prefab, "Owner clears terrain override");
        Set(terrain, "mSlideEffectKey", 8); map.HaveLock = true; map.Slide = true;
        Need((GameObject)Call(terrain, "GetEffect", GroundType.Shallow, Vector2.right) == alternate && map.Queries == 1, "Source slide-area branch precedes ground override");
        map.HaveLock = false;
        var sensor = new MovementSensor(inactive.transform, map); Set(sensor, "mMoving", true); Set(sensor, "mLastGridMask", 64); Set(sensor, "mLastMovingDir", Vector2.up);
        Set(terrain, "mMovingSensor", sensor); Set(terrain, "mMyEntity", entity);
        Call(terrain, "OnStartMoving"); Need(((MyPlayable)Get(terrain, "mRunningLoopPlayable")).Prefab == prefab, "Original terrain playable start");
        Call(terrain, "OnDisable"); Need(Get(terrain, "mRunningLoopPlayable") == null, "Disable stops original terrain loop");
        config.Dispose(); config.Dispose(); Need(loader.Disposals == 2, "Source config owns each cached GUID lease exactly once");
        var appearance = inactive.AddComponent<AppearanceMecanim>();
        var shallow = new ECCharacterShallowEffectView { MyContainerHandler = map };
        Set(shallow, "mAppearanceRenderer", appearance); Set(shallow, "mBridge", new Bridge(inactive));
        for (int round = 0; round < 2; round++)
        {
            Call(shallow, "Load");
            var updated = (Action<IEnumerable<Material>>)Get(appearance, "OnGetUpdatedSharedMaterialsEvent");
            Need(updated.GetInvocationList().Length == 1, "Original shallow view listens to its actual renderer");
            updated(Array.Empty<Material>()); ((Zjcs.Official.EntityViews.IUpdatable)shallow).Update();
            Need(Get(shallow, "mSpineShallowController") != null, "Original shallow controller initializes after material publication");
            Call(shallow, "Unload");
            Need(Get(appearance, "OnGetUpdatedSharedMaterialsEvent") == null && Get(shallow, "mMaterials") == null
                && Get(shallow, "mSpineShallowController") == null, "Original shallow unload releases controller and material subscription");
        }
        // Exercise real original transform notifications without touching system input.
        var parent = new GameObject("Transform lock source"); parent.transform.SetParent(root.transform, false);
        var transform = parent.AddComponent<MyTransform>(); transform.Scale = new Vector3(-2, 3, -4);
        var child = new GameObject("Transform lock target"); child.transform.SetParent(parent.transform, false); child.transform.localScale = new Vector3(5, -6, 7);
        child.AddComponent<TransformLocker>(); yield return null;
        Need(child.transform.localScale == new Vector3(-5, 6, -7) && Quaternion.Angle(child.transform.rotation, Quaternion.identity) < .001f,
            "Source transform lock preserves magnitude and follows scale signs");
        transform.Rotation = Quaternion.Euler(0, 0, 45);
        Need(Quaternion.Angle(child.transform.rotation, Quaternion.identity) < .1f, "Original rotation event resets world rotation: " + child.transform.rotation);
        transform.Scale = Vector3.one;
        Need(child.transform.localScale == new Vector3(5, 6, 7), "Original scale event updates local signs: " + child.transform.localScale);
        Object.Destroy(child); yield return null; transform.Scale = -Vector3.one;
        scope.Dispose(); Object.Destroy(config); Object.Destroy(root); yield return null;
        Debug.Log("MAP_CHARACTER_EFFECT_CHECKS_PASSED");
    }
    sealed class Override : ITerrainStepEffectOverride { public MonoDictionary<GroundType,int> EffectKeys { get; } = new MonoDictionary<GroundType,int>(); }
    sealed class Bridge : IECViewBridge
    {
        public Bridge(GameObject owner){GameObject=owner;}
        public GameObject GameObject{get;} public IServiceProvider ServiceProvider=>null;
        public System.Threading.CancellationToken DestroyCancellationToken=>default;
        public IClientVisibilitySupporter ClientVisibilitySupporter=>null;
        public IEntityFadeAnimationBridge EntityFadeAnimationBridge=>null;
        public long StartCoroutine(IEnumerator routine)=>throw new NotSupportedException();
        public void StopCoroutine(long id)=>throw new NotSupportedException();
        public T GetView<T>() where T:class,IECView=>null;
    }
    sealed class Map : IMapMovementContainer, IMapMovementGround, IMapCharacterSlideArea
    {
        public Zjcs.Official.EntityContainers.MyContainer MyContainer => null;
        public IMapMovementGround GridGround => this;
        public bool HaveLock { get; set; } public bool Slide; public int Queries;
        public bool IsSlideArea(Pos2d position) { Queries++; return Slide; }
        public Pos2d PosToGrid(Vector3 p) => new Pos2d((int)p.x,(int)p.y);
        public int GetGridMask(Pos2d p) => 64;
    }
    sealed class Loader : IProfessionImageResourceLoader
    {
        readonly GameObject vertical, horizontal; public int Loads, Disposals;
        public Loader(GameObject vertical, GameObject horizontal) { this.vertical=vertical; this.horizontal=horizontal; }
        public IProfessionAssetOperation<T> LoadAssetByGuid<T>(string guid) where T : Object
        { Loads++; return new Lease<T>((T)(Object)(guid=="vertical"?vertical:horizontal),()=>Disposals++); }
        public IProfessionAssetOperation<T> LoadAsset<T>(string p) where T:Object => throw new NotSupportedException();
        public IProfessionAssetOperation<T> LoadAssetAsync<T>(string p) where T:Object => throw new NotSupportedException();
        public IProfessionAssetOperation<T> LoadAssetAsyncByGuid<T>(string p) where T:Object => throw new NotSupportedException();
    }
    sealed class Lease<T> : IProfessionAssetOperation<T> where T:Object
    {
        Action dispose; public Lease(T result,Action dispose){Result=result;this.dispose=dispose;}
        public T Result{get;} public int Status=>2; public bool IsValid=>dispose!=null;
        public event Action<IProfessionAssetOperation<T>> Completed {add{} remove{}}
        public void Dispose(){var action=dispose;dispose=null;action?.Invoke();}
    }
    sealed class Visibility : IClientVisibilitySupporter
    {
        Action updated; public int Count=>updated?.GetInvocationList().Length??0;
        public bool IsVisible{get;private set;}=true;
        public event Action OnVisibleUpdate {add=>updated+=value;remove=>updated-=value;}
        public event Action OnShow{add{}remove{}} public event Action OnHide{add{}remove{}}
        public void Show(bool visible){IsVisible=visible;updated?.Invoke();}
        public bool SetEntityVisible(int key,bool visible){Show(visible);return true;}
        public void SetForceVisible(bool value)=>Show(value); public void ResetVisibility(){}
        public void Register(ECViewEntityBinding entity){} public void Unregister(){}
        public IEntityFadeAnimationSupporter GetFadeAnimationSupporter()=>throw new NotSupportedException();
        public bool NeedStop()=>false;
    }
}
