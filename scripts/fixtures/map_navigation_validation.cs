using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Offline.World;
using Zjcs.Offline.World.MainlinePlayerState;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Offline.World.NativeMapRootPresentation;
using Zjcs.Offline.World.MapGridVisibility;
using Zjcs.Official.World;
using Zjcs.Presentation.World;
using Zjcs.Presentation.Combat;
using Zjcs.Presentation.CharacterCreation;
using A = Zjcs.Official.World.Map13Navigation;
using P = Zjcs.Official.World.NativeTerrain.Common.Pos2d;
using Object = UnityEngine.Object;

[InitializeOnLoad]
public static class MapNavigationValidation
{
    const string Key = "Zjcs.MapNavigationValidation";
    static MapNavigationValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Key, false))
                new GameObject("Map navigation checks").AddComponent<MapNavigationRunner>();
        };
    }
    public static void Run() { SessionState.SetBool(Key, true); EditorApplication.EnterPlaymode(); }
    public static void Finish(Exception error)
    {
        SessionState.SetBool(Key, false);
        if (error == null) Debug.Log("MAP_NAVIGATION_PASSED"); else Debug.LogException(error);
        EditorApplication.Exit(error == null ? 0 : 1);
    }
}

public sealed class MapNavigationRunner : MonoBehaviour
{
    const BindingFlags All = BindingFlags.Instance | BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic;
    static object Get(object owner, string name)
    {
        var field = owner.GetType().GetField(name, All);
        if (field != null) return field.GetValue(owner);
        var property = owner.GetType().GetProperty(name, All);
        if (property != null) return property.GetValue(owner);
        throw new MissingMemberException(owner.GetType().FullName, name);
    }
    static void Set(object owner, string name, object value)
    {
        var field = owner.GetType().GetField(name, All);
        if (field != null) { field.SetValue(owner, value); return; }
        var property = owner.GetType().GetProperty(name, All);
        if (property != null) { property.SetValue(owner, value); return; }
        throw new MissingMemberException(owner.GetType().FullName, name);
    }
    static object Call(object owner, string name, params object[] args) => owner.GetType().GetMethod(name, All).Invoke(owner, args);
    static void Need(bool value, string message) { if (!value) throw new InvalidOperationException(message); }
    static MapGridPoint Point(int[] value) => new MapGridPoint(value[0], value[1]);
    static bool Equal(List<MapGridPoint> left, List<P> right) => left == null ? right == null
        : right != null && left.SequenceEqual(right.Select(p => new MapGridPoint(p.X, p.Y)));
    Exception logged;
    void OnEnable() => Application.logMessageReceived += Log;
    void OnDisable() => Application.logMessageReceived -= Log;
    void Log(string text, string stack, LogType type)
    { if (logged == null && (type == LogType.Error || type == LogType.Exception)) logged = new Exception(text + "\n" + stack); }
    IEnumerator Start()
    {
        AudioListener.volume = 0; Application.runInBackground = true;
        var steps = Check();
        while (true)
        {
            object next;
            try { if (!steps.MoveNext()) break; next = steps.Current; }
            catch (Exception error) { MapNavigationValidation.Finish(error); yield break; }
            yield return next;
        }
        MapNavigationValidation.Finish(logged);
    }

    sealed class Ground : IOfficialMapMovementRules, A.IAStarMovableHandler
    {
        public readonly HashSet<MapGridPoint> Blocked = new HashSet<MapGridPoint>();
        public readonly HashSet<string> Cross = new HashSet<string>();
        public bool IsFit(MapGridPoint p) => p.X >= 0 && p.Y >= 0 && p.X < 12 && p.Y < 12 && !Blocked.Contains(p);
        public bool CanMoveToNext(MapGridPoint a, MapGridPoint b) => !Cross.Contains(a.X + "," + a.Y + ">" + b.X + "," + b.Y);
        public bool IsFit(P p, A.IAStarMoveCustomContext _) => IsFit(new MapGridPoint(p.X, p.Y));
        public bool CanMoveToNext(P a, P b) => CanMoveToNext(new MapGridPoint(a.X, a.Y), new MapGridPoint(b.X, b.Y));
    }
    static void CompareOriginalPathfinder()
    {
        var random = new System.Random(1743);
        for (int sample = 0; sample < 160; sample++)
        {
            var ground = new Ground();
            for (int y = 0; y < 12; y++) for (int x = 0; x < 12; x++)
                if (random.Next(4) == 0) ground.Blocked.Add(new MapGridPoint(x, y));
            ground.Cross.Add("3,4>3,5");
            var start = new MapGridPoint(random.Next(12), random.Next(12));
            var end = sample % 17 == 0 ? start : new MapGridPoint(random.Next(12), random.Next(12));
            var body = sample % 3 == 0 ? new[] { new MapGridPoint(0, 0), new MapGridPoint(1, 0) } : new[] { new MapGridPoint(0, 0) };
            var first = sample % 4 == 0 ? new[] { new MapGridPoint(5, 5) } : null;
            Func<MapGridPoint, bool> canEnd = sample % 5 == 0 ? p => p.X == 7 && p.Y == 7 : (Func<MapGridPoint, bool>)null;
            int max = sample % 7 == 0 ? 6 : -1;
            var request = new OfficialMapPathRequest { Start = start, End = end, PreciseTarget = sample % 2 == 0,
                PreferDistance = sample % 3, MaxSteps = max, BodyOffsets = body, FirstSteps = first, CanEnd = canEnd };
            var builder = new A.FindPathArgContext.Builder(new P(start.X, start.Y), new P(end.X, end.Y))
                .WithPreciseTarget(request.PreciseTarget).WithPreferDist(request.PreferDistance).WithMaxStep(max)
                .WithBodyRanges(body.Select(p => new P(p.X, p.Y)).ToList()).WithCustomContext(new A.DefaultAStarMoveCustomContext(65));
            if (first != null) builder.WithFirstStepPosList(first.Select(p => new P(p.X, p.Y)).ToList());
            if (canEnd != null) builder.WithCheckEndDel(p => canEnd(new MapGridPoint(p.X, p.Y)));
            Need(Equal(OfficialMapPathfinder.FindPath(ground, request), A.AStarUtils.FindPath(ground, builder.Build())), "Original AStar branch/order differs: " + sample);
        }
    }
    sealed class Assets : IWorldMapAssets
    {
        readonly OfficialMapDefinition definition;
        public Assets(OfficialMapDefinition definition) => this.definition = definition;
        public WorldMapAssets Load(int _) => new WorldMapAssets(definition, null, null);
    }

    IEnumerator Check()
    {
        CompareOriginalPathfinder();
        string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        var definition = JsonUtility.FromJson<OfficialMapDefinition>(AssetDatabase.LoadAssetAtPath<TextAsset>("Assets/Official/World/Map/10/map10.json").text);
        using var world = new MainlineSharedWorld(Resources.Load<NativeMap14SharedAssemblyCatalog>("Map14/Native/shared-assembly-catalog"), 10, 20);
        var load = world.LoadClient(_ => 1, 21); while (load.MoveNext()) yield return load.Current;
        var visibilityConfig = JsonUtility.FromJson<OfflineMapGridVisibility.Configuration>(Resources.Load<TextAsset>("World/Mainline/Visibility/Map10/visibility").text);
        var visibilityBodies = JsonUtility.FromJson<OfflineMapGridVisibility.BodyConfiguration>(Resources.Load<TextAsset>("World/Mainline/Visibility/Map10/bodies").text);
        using var visibility = new OfflineMapGridVisibility(visibilityConfig, visibilityBodies, new P(23, 22), null,
            Array.Empty<int>(), p => 0, _ => true);
        NativeMapRootVisibilitySnapshot.Restore(world, visibility.Snapshot());
        var save = new OfflineMainlineSave(); save.Player.CharacterCreated = true; save.Player.CharacterName = "Navigation test";
        save.Player.Level = 1; save.Player.SubRank = 1; save.Player.InitialWeaponType = 201;
        save.Player.Wardrobe.Sex = 1; save.Player.Wardrobe.Profession = 1;
        save.Player.ProfessionLevels.Add(new OfflineProfessionLevel { Profession = 1, Level = 1 });
        var points = ((IDictionary)Get(world.Data.Placement, "MaxRegionProgressDict")).Keys.Cast<int>().ToDictionary(r => r, _ => 0);
        save.World.Maps.Add(new OfflineMapProgress { MapClassId = 10, Regions = points.Keys.Select(r => new OfflineRegionProgress { Region = r }).ToList() });
        var player = MainlineSharedPlayerProjection.Create(world, save, 731, _ => points);
        world.StartClient(player, 23, 22);
        int[][] route = null;
        MapGridPoint destination = default, replacement = default;
        var probe = OfficialWorldMapSession.Load(new Assets(definition), 10);
        var candidates = new List<MapGridPoint>();
        for (int y = 17; y <= 27; y++) for (int x = 18; x <= 28; x++)
        {
            var target = new MapGridPoint(x, y);
            var nativeRoute = world.FindCharacterPath(23, 22, x, y);
            var localRoute = probe.FindPath(new OfficialMapPathRequest { Start = new MapGridPoint(23, 22), End = target,
                PreciseTarget = true, BodyOffsets = new[] { new MapGridPoint(0, 0) } });
            if (nativeRoute == null || nativeRoute.Length < 4 || !Point(nativeRoute.Last()).Equals(target)
                || localRoute == null || localRoute.Count < 4 || !localRoute.Last().Equals(target)) continue;
            candidates.Add(target);
            if (route == null) { route = nativeRoute; destination = target; }
        }
        Need(candidates.Count > 1, "Original and projected ground have distinct reachable route targets near the character");
        replacement = candidates.Last();
        Need(route != null && route.Length > 2, "The actual original island character finds a multi-cell route");
        var originalEntities = (IDictionary)Get(world.Root.Container, "EntityDict");
        int stageChecks = 0;
        foreach (object entity in originalEntities.Values)
        {
            object stage = entity.GetType().GetMethod("GetComponent", new[] { typeof(Type) }).Invoke(entity, new[] { world.Assemblies.CommonType("WorldStageComponent") });
            if (stage == null) continue;
            int id = world.GetPlacementId(Get(entity, "Id"));
            if (id <= 0) continue;
            Need(world.HasNavigationStage(id), "Placement lookup finds its original live stage");
            var grid = Get(stage, "GridTransform"); var p = Get(grid, "Pos");
            int x = (int)Get(p, "X"), y = (int)Get(p, "Y");
            for (int dx = -2; dx <= 2; dx++) for (int dy = -2; dy <= 2; dy++)
                Need(world.IsInStageInteractionRange(id, x + dx, y + dy) == (bool)stage.GetType().GetMethod("InInteractiveRange").Invoke(stage,
                    new[] { Activator.CreateInstance(world.Assemblies.CommonType("Pos2d"), x + dx, y + dy) }), "Original stage range branch differs");
            if (++stageChecks == 6) break;
        }
        Need(stageChecks > 0 && !world.HasNavigationStage(int.MaxValue), "Missing stages remain missing");

        var hostObject = new GameObject("Production shared navigation host");
        var host = hostObject.AddComponent<OfficialMainlineMapRuntime>(); host.enabled = false;
        var session = OfficialWorldMapSession.Load(new Assets(definition), 10);
        Set(host, "session", session); Set(host, "mapClassId", 10); Set(host, "slotId", "slot-1");
        object nav = Get(host, "navigation");
        Type hostType = typeof(OfficialMainlineMapRuntime);
        Type puzzleType = hostType.GetNestedType("OfficialMainlinePuzzleModule", All);
        Set(host, "puzzleModule", Activator.CreateInstance(puzzleType, All, null, new object[] { host }, null));
        Type lifecycle = hostType.GetNestedType("MapLifecycle", All);
        Set(host, "mapLifecycle", lifecycle.GetMethod("Create", All).Invoke(null, new object[] { host }));
        object local = Activator.CreateInstance(hostType.Assembly.GetType("Zjcs.Presentation.World.Map10LocalSave"));
        Set(local, "slotId", "slot-1"); Set(host, "localSave", local);
        string path = Path.Combine(work, "saves", "map-10-save.json"); Set(host, "mapSavePath", path);
        var mapRoot = new GameObject("Original map coordinates"); Set(host, "mapRoot", mapRoot.transform);
        var origin = definition.Navigation.Origin;
        var gridOrigin = new Vector3(origin.X, origin.Y, origin.Z);
        Set(host, "mapGridProjection", new PlanarGridProjection(mapRoot.transform, gridOrigin));
        var model = CharacterCreationNativeModelFactory.CreateArenaGuardModel(1, 1, null);
        var avatar = (GameObject)Call(host, "MountMap11Player", model); Set(host, "avatar", avatar);
        var camera = new GameObject("Isolated navigation camera").AddComponent<Camera>();
        camera.orthographic = true; camera.orthographicSize = 12f; camera.transform.position = gridOrigin + new Vector3(23, 22, -10);
        var render = new RenderTexture(608, 1080, 24); render.Create(); camera.targetTexture = render; Set(host, "worldCamera", camera);
        var terrain = new GameObject("Actual island terrain").AddComponent<OfficialMap10TerrainView>();
        terrain.Initialize(AssetDatabase.LoadAssetAtPath<TextAsset>("Assets/Official/World/Map/10/map10.geom.bytes"));
        Call(nav, "SetAvatarPosition", new MapGridPoint(23, 22));
        var events = new GameObject("Isolated UI events").AddComponent<EventSystem>();
        var initial = (List<MapGridPoint>)Call(nav, "FindPath", new MapGridPoint(23, 22), destination, true, 0, null);
        Need(initial.Count > 2, "Production fallback path has multiple segments");
        Set(host, "mainlineSharedWorld", world);
        var nativePath = (List<MapGridPoint>)Call(nav, "FindPath", new MapGridPoint(23, 22), destination, true, 0, null);
        Need(nativePath.SequenceEqual(route.Select(Point)), "Production ordinary-map routing calls the live original character mover");
        Set(host, "mainlineSharedWorld", null);
        int clicks = 0;
        nav.GetType().GetEvent("MoveClickSucceeded").AddEventHandler(nav, (Action)(() => clicks++));
        void Press(MapGridPoint point)
        {
            Vector2 press = camera.WorldToScreenPoint(gridOrigin + new Vector3(point.X, point.Y, -.1f));
            host.PointerPressProvider = () => press;
            Call(nav, "ProcessMapPointerPress", false);
            host.PointerPressProvider = () => null;
        }
        Press(destination); Need(clicks == 1, "Injected pointer starts the production route");
        Call(nav, "AdvanceMovement", .04f);
        Vector3 beforeRetarget = avatar.transform.position;
        var overlay = new GameObject("Actual UI raycast blocker", typeof(RectTransform), typeof(Canvas), typeof(GraphicRaycaster));
        var canvas = overlay.GetComponent<Canvas>(); canvas.renderMode = RenderMode.ScreenSpaceCamera; canvas.worldCamera = camera; canvas.planeDistance = 1;
        var blocker = new GameObject("Blocking UI", typeof(RectTransform), typeof(Image)); blocker.transform.SetParent(overlay.transform, false);
        var blockRect = blocker.GetComponent<RectTransform>(); blockRect.anchorMin = Vector2.zero; blockRect.anchorMax = Vector2.one;
        blockRect.offsetMin = blockRect.offsetMax = Vector2.zero;
        yield return null; Canvas.ForceUpdateCanvases();
        Press(replacement); Need(clicks == 1, "UI occlusion also blocks replacement clicks during movement");
        overlay.SetActive(false); Object.Destroy(overlay);
        Press(replacement);
        Need(clicks == 2 && avatar.transform.position == beforeRetarget, "Mid-segment retarget preserves current rendered position");
        for (int frame = 0; frame < 200 && (bool)Get(nav, "IsMoving"); frame++) { Call(nav, "AdvanceMovement", .05f); yield return null; }
        Need(!(bool)Get(nav, "IsMoving") && ((MapGridPoint)Get(nav, "currentGrid")).Equals(replacement), "Replacement route reaches its target");
        Need(File.Exists(path), "Committed movement writes only the isolated map save");
        object cold = JsonUtility.FromJson(File.ReadAllText(path), local.GetType());
        Need((int)Get(cold, "gridX") == replacement.X && (int)Get(cold, "gridY") == replacement.Y, "Cold disk read restores the committed target");
        Press(destination); Call(nav, "AdvanceMovement", .04f); host.CancelMapNavigation();
        Need(!(bool)Get(nav, "IsMoving") && avatar.transform.position == (Vector3)Call(nav, "GridToWorld", Get(nav, "currentGrid")), "Cancel restores the committed cell and clears tracking");
        byte[] durable = File.ReadAllBytes(path);
        Press(destination);
        string failurePath = Path.Combine(work, "blocked-save-path"); Directory.CreateDirectory(failurePath); Set(host, "mapSavePath", failurePath);
        MapGridPoint prior = (MapGridPoint)Get(nav, "currentGrid");
        for (int frame = 0; frame < 20 && (bool)Get(nav, "IsMoving"); frame++) Call(nav, "AdvanceMovement", .1f);
        Need(!(bool)Get(nav, "IsMoving") && ((MapGridPoint)Get(nav, "currentGrid")).Equals(prior), "Failed persistence rolls back movement");
        Need(File.ReadAllBytes(path).SequenceEqual(durable), "Failed movement preserves the last durable save");
        Need(!(bool)Call(nav,"TryTransferToStandableGrid",destination)
            && ((MapGridPoint)Get(nav,"currentGrid")).Equals(prior),"Failed teleport persistence restores its committed cell");
        Set(host, "mapSavePath", path);
        Need((bool)Call(nav,"TryTransferToStandableGrid",destination)
            && ((MapGridPoint)Get(nav,"currentGrid")).Equals(destination),"Local transfer commits its actual standable landing");
        string transferJson=File.ReadAllText(path);
        Need(transferJson.Contains("\"gridX\": " + destination.X),"The saved transfer landing matches the world character");
        Set(host, "storyRunning", true); Press(destination);
        Need(!(bool)Get(nav, "IsMoving"), "Ordinary clicks cannot interrupt a story-controlled route");
        Set(host, "storyRunning", false);
        camera.orthographicSize = 4;
        camera.transform.position = avatar.transform.position + new Vector3(0, 1, -10);
        yield return null; camera.Render();
        var pixels = new Texture2D(render.width, render.height, TextureFormat.RGBA32, false); RenderTexture.active = render;
        pixels.ReadPixels(new Rect(0, 0, render.width, render.height), 0, 0); pixels.Apply();
        File.WriteAllBytes(Path.Combine(work, "map-navigation.png"), pixels.EncodeToPNG()); RenderTexture.active = null;
        Need(avatar.GetComponentsInChildren<Renderer>(true).Any(r => r.enabled && r.gameObject.activeInHierarchy), "Actual official character model renders on the route");
        Call(nav, "StopMovement"); Set(host, "session", null);
        Object.Destroy(hostObject); Object.Destroy(avatar); Object.Destroy(mapRoot); Object.Destroy(terrain.gameObject); Object.Destroy(events.gameObject);
        camera.targetTexture = null; render.Release(); Object.Destroy(render); Object.Destroy(camera.gameObject); Object.Destroy(pixels);
        Debug.Log("MAP_NAVIGATION_CHECKS: 160 original AStar comparisons, real native mover/stages, injected clicks, continuous retarget, arrival, cancellation, save rollback and cold restoration.");
    }
}
