using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEngine;
using Zjcs.Offline.HomeExperienceUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.World;
using Zjcs.Offline.World.MapGridVisibility;
using Zjcs.Offline.World.NativeCamera;
using Pointer = Zjcs.Official.HomeCamera.CameraPointerInput;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.World.NativeTerrain.Common;
using Zjcs.Presentation.World;

public static class Map10ChickFlightValidation
{
    const BindingFlags Flags = BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance;
    static object Read(object value, string name) => (value.GetType().GetField(name, Flags) ?? throw new MissingFieldException(value.GetType().FullName, name)).GetValue(value);
    static object Member(object value, string name) => value.GetType().GetProperty(name, Flags)?.GetValue(value) ?? Read(value, name);
    static object Call(object value, string name, params object[] arguments) => value.GetType().GetMethods(Flags)
        .Single(method => method.Name == name && !method.ContainsGenericParameters && method.GetParameters().Length == arguments.Length
            && method.GetParameters().Select((parameter, index) => arguments[index] == null || parameter.ParameterType.IsInstanceOfType(arguments[index])).All(result => result))
        .Invoke(value, arguments);
    static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); }

    public static IEnumerator Check(OfficialMainlineMapRuntime runtime)
    {
        Require(runtime.AutoStartPaused && !(bool)Read(runtime, "storyRunning"), "Prepare a controlled prefix before checking the two automatic flights");
        var session = (OfflineMainlineProgressSession)Read(runtime, "progressionSave");
        var regions = Read(runtime, "regions");
        var entities = ((IDictionary)Read(runtime, "mapEntities")).Values.Cast<object>().ToArray();
        var configuration = ((IDictionary)Member(regions, "regionConfigs")).Values.Cast<object>().ToArray();
        int level = configuration.Max(region => (int)Read(region, "Level"));
        long experience = OfflineHomeExperienceConfiguration.LoadDefault().CreateTables().LevelExpParser.GetExp(1, level);
        var growth = (OfflineCharacterProgressionService)Read(runtime, "progression");
        if (session.Save.Player.Experience < experience)
            Require(growth.AwardExperience(experience - session.Save.Player.Experience, "chick-flight-validation:region-prefix").IsApplied,
                "The actual experience service prepares the isolated region prefix");
        // These are controlled region prerequisites, not a claim that their
        // individual interactions or the preceding campaign have been tested.
        foreach (var entity in entities.Where(entity => !new[] { 303, 315, 403, 423 }.Contains((int)Read(entity, "PlacementId"))))
            Call(runtime, "CompleteEntity", entity);
        Call(runtime, "RefreshEntityActivity");
        yield return null;

        var scope = (NativeStoryNpcScope)Read(runtime, "nativeStoryNpcs");
        // A resumed completed rescue has no live temporary NPC container.
        // The first ordinary flight creates it through the production entry.
        var graphTable = (IDictionary)Read(runtime, "stories");
        var first = entities.Single(entity => (int)Read(entity, "PlacementId") == 315);
        var second = entities.Single(entity => (int)Read(entity, "PlacementId") == 423);
        Require(!(bool)Call(runtime, "CanAutoStartStory", graphTable["ChickFly"])
            && !(bool)Call(runtime, "CanAutoStartStory", graphTable["ChickFly2"]),
            "Neither flight condition is satisfied before its corresponding original monster ends");

        Call(runtime, "CompleteEntity", first);
        Call(runtime, "RefreshEntityActivity"); yield return null;
        Require((bool)Call(runtime, "CanAutoStartStory", graphTable["ChickFly"])
            && !(bool)Call(runtime, "CanAutoStartStory", graphTable["ChickFly2"]),
            "The third-island monster end enables only its authored flight condition");
        yield return Walk(runtime, new MapGridPoint(39, 45));
        yield return Flight(runtime, "ChickFly", new Pos2d(39, 45), new Pos2d(35, 46), -1, true);

        scope = (NativeStoryNpcScope)Read(runtime, "nativeStoryNpcs");
        Call(runtime, "CompleteEntity", second);
        Call(runtime, "RefreshEntityActivity"); yield return null;
        Require((bool)Call(runtime, "CanAutoStartStory", graphTable["ChickFly2"]),
            "The fourth-island monster end enables the second authored flight condition");
        yield return Walk(runtime, new MapGridPoint(20, 39));
        yield return Flight(runtime, "ChickFly2", new Pos2d(20, 39), new Pos2d(24, 33), -2, false);
        Require(ReferenceEquals(scope, Read(runtime, "nativeStoryNpcs"))
            && scope.MyContainer.MyClientEntityHandler.ClientEntities.Count == 0
            && scope.MyContainer.MyClientStoryNPCEntityHandler.ClientEntities.Count == 0,
            "Both actual client handlers keep their map lifetime and release their actors");
        Debug.Log("MAP10_CHICK_FLIGHTS_FULL_GRAPHS_PASSED");
    }

    static IEnumerator Walk(OfficialMainlineMapRuntime runtime, MapGridPoint destination)
    {
        var navigation = Read(runtime, "navigation");
        var current = (MapGridPoint)Read(navigation, "currentGrid");
        if (current.Equals(destination)) yield break;
        var planner = typeof(Map10SavingChickValidation).GetMethod("PlanVisibleApproach", BindingFlags.Static | BindingFlags.NonPublic);
        var route = (int[][])planner.Invoke(null, new[] { (object)runtime, Read(runtime, "mainlineSharedWorld"), Read(runtime, "regions"), current, destination });
        Require(route?.Length > 0 && route.Last()[0] == destination.X && route.Last()[1] == destination.Y,
            "Original geometry provides an accessible approach to the next flight: " + destination.X + "," + destination.Y);
        foreach (var step in route.Skip(1))
        {
            Require((bool)Call(navigation, "StartMovement", new MapGridPoint(step[0], step[1]), null),
                "Production navigation accepts the next revealed flight approach tile: " + step[0] + "," + step[1]);
            float deadline = Time.realtimeSinceStartup + 15;
            while (Read(navigation, "movementPath") != null)
            { Require(Time.realtimeSinceStartup < deadline, "The player reaches the flight approach tile"); yield return null; }
            current = (MapGridPoint)Read(navigation, "currentGrid");
            Require(current.X == step[0] && current.Y == step[1], "The actual player reaches the requested flight approach tile");
            yield return null;
        }
    }

    static IEnumerator Flight(OfficialMainlineMapRuntime runtime, string key, Pos2d start, Pos2d destination, int entityId, bool runs)
    {
        // Original GridVisibilityAgentComponent installs GetPosVisibility on
        // Ground.CheckStandHandler. Original AStarUtils returns its closest
        // reachable node when the authored destination is still under fog.
        var visibility = (OfflineMapGridVisibility)Read(runtime, "mapGridVisibility");
        if (runs) Require(visibility.IsVisible(destination)
            && (destination == new Pos2d(25, 47) || !visibility.IsVisible(new Pos2d(25, 47))),
            "The expected endpoint follows the current visibility of the authored target");
        yield return PanToPlayer(runtime);
        NativeStoryNpcScope scope = null;
        var graphs = ((IDictionary)Read(runtime, "stories")).Values.Cast<Map10RuntimeStory>().ToArray();
        Debug.Log("Flight eligible stories: " + string.Join(",", graphs.Where(graph => graph.autoRunOnMeetCondition
            && graph.maxCount > (int)Call(runtime, "GetStoryPlayCount", graph.key) && (bool)Call(runtime, "CanAutoStartStory", graph)).Select(graph => graph.key)));
        runtime.AutoStartPaused = false;
        Call(runtime, "EvaluateAutoStartStories");
        runtime.AutoStartPaused = true;
        Require((string)Read(runtime, "activeStoryRootKey") == key, "The actual automatic dispatcher selects the authored flight: " + key);
        Debug.Log("MAP10_" + key.ToUpperInvariant() + "_AUTO_TRIGGER_PASSED");
        var actors = (Dictionary<int, GameObject>)Read(runtime, "storyEntities");
        bool observed = false, started = false, stopped = false, restored = false, facing = false, captured = false;
        Pos2d endpoint = default;
        Pos2d nativePathEndpoint = default;
        MyEntity actor = null;
        Animator animator = null;
        MoveAgent movement = null;
        var visited = new HashSet<Pos2d>();
        float deadline = Time.realtimeSinceStartup + 90;
        while ((int)Call(runtime, "GetStoryPlayCount", key) == 0)
        {
            Require(Time.realtimeSinceStartup < deadline && (bool)Read(runtime, "storyRunning"), "The complete source flight graph reaches its finish: " + key);
            if (actors.TryGetValue(61, out var target) && target)
            {
                if (!observed)
                {
                    scope = (NativeStoryNpcScope)Read(runtime, "nativeStoryNpcs");
                    actor = target.GetComponent<MyEntity>();
                    Require(actor && actor.myStarted && actor.Id.ContainerId == scope.MyContainer.Id && actor.Id.EntityId == entityId,
                        "The original ordinary client handler creates the authored actor with its own counter");
                    Require(ReferenceEquals(scope.MyContainer.MyClientEntityHandler.GetClientEntity(entityId), actor)
                        && scope.MyContainer.MyClientStoryNPCEntityHandler.ClientEntities.Count == 0,
                        "The ordinary flight actor belongs to the original ordinary handler");
                    Require(actor.myGridTransform.GetClientGrid() == start, "The native actor starts at its exact authored tile");
                    movement = actor.GetComponent<MoveAgent>(); animator = actor.GetComponentInChildren<Animator>(true);
                    Require(movement && animator && target.GetComponentInChildren<Spine.Unity.SkeletonMecanim>(true).valid,
                        "The complete current native actor and its real movement and animation components are live");
                    var active = (Map10RuntimeStory)Read(runtime, "activeStory");
                    var moveNode = active.nodes.Single(value => value.type == "MapEntityMoveNode");
                    Type fieldsType = typeof(OfficialMainlineMapRuntime).GetNestedType("NativeMoveFields", BindingFlags.NonPublic);
                    object fields = JsonUtility.FromJson(moveNode.sourceJson, fieldsType);
                    var authoredDestination = (Pos2d)fieldsType.GetField("Destination", Flags).GetValue(fields);
                    if ((int)fieldsType.GetField("UseCoordinateType", Flags).GetValue(fields) == 1)
                        authoredDestination += start;
                    var nativePath = (IList)Call(runtime, "BuildNativeStoryPath", actor, fields, start, authoredDestination);
                    Require(nativePath != null && nativePath.Count > 0, "The original grid mover returns a reachable story path");
                    nativePathEndpoint = (Pos2d)nativePath[nativePath.Count - 1];
                    observed = true;
                }
                if (!started && movement.IsMoving)
                {
                    started = true;
                    Require(animator.GetBool("run") == runs, "The graph's own playable selection controls the original run parameter");
                    Action<GameObject> onStop = null;
                    onStop = _ => {
                        stopped = true; endpoint = actor.myGridTransform.GetClientGrid();
                        restored = !animator.GetBool("run"); facing = !actor.myGridTransform.GetVisualFlipX();
                        movement.OnStopMove -= onStop;
                    };
                    movement.OnStopMove += onStop;
                }
                if (started)
                {
                    var grid = actor.myGridTransform.GetClientGrid(); visited.Add(grid);
                    if (!captured && Pos2d.RealDistance(start, grid) > 1)
                    {
                        captured = true; yield return new WaitForEndOfFrame();
                        ScreenCapture.CaptureScreenshot(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), key + "-native-movement.png"));
                        yield return new WaitForEndOfFrame();
                    }
                }
            }
            yield return null;
        }
        Require(observed && started && stopped && endpoint == nativePathEndpoint && restored && facing && captured,
            "The original flight reaches the native grid-mover path endpoint and restores animation/facing before removal: " + key
                + " observed=" + observed + " started=" + started + " stopped=" + stopped + " endpoint=" + endpoint.X + "," + endpoint.Y
                + " nativePathEndpoint=" + nativePathEndpoint.X + "," + nativePathEndpoint.Y
                + " runRestored=" + restored + " facing=" + facing + " captured=" + captured);
        if (!runs) Require(visited.Contains(new Pos2d(20, 35)) && visited.Contains(new Pos2d(23, 33)),
            "The second flight follows the authored corner tiles and ends at the path's last tile, not its unused Destination field");
        Require((int)Call(runtime, "GetStoryPlayCount", key) == 1 && !(bool)Read(runtime, "storyRunning")
            && scope.MyContainer.MyClientEntityHandler.GetClientEntity(entityId) == null,
            "Only the original finish records completion and the official removal handler releases the original identity");
        int placement = key == "ChickFly" ? 303 : 403;
        Require((bool)Call(runtime, "IsMapLogicEntityDestroyed", placement), "The authored node ends the corresponding placed chick");
        var placed = (GameObject)Call(Read(runtime, "entityView"), "FindEntityObject", placement);
        Require(!placed || !placed.activeInHierarchy, "The corresponding placed chick display is removed from the real map");
        Debug.Log("MAP10_" + key.ToUpperInvariant() + "_FULL_GRAPH_PASSED");
    }

    static IEnumerator PanToPlayer(OfficialMainlineMapRuntime runtime)
    {
        var session = (OfflineWorldCameraSession)Read(runtime, "nativeWorldCamera");
        var camera = session.Rig.Camera;
        var avatar = (GameObject)Read(runtime, "avatar");
        var oldDown = Pointer.MouseButtonDown; var oldUp = Pointer.MouseButtonUp;
        var oldHeld = Pointer.MouseButton; var oldPosition = Pointer.Position;
        bool down = false, up = false, held = false;
        Vector3 position = new Vector3(Screen.width * .5f, Screen.height * .5f, 0);
        try
        {
            Pointer.MouseButtonDown = button => button == 0 && down;
            Pointer.MouseButtonUp = button => button == 0 && up;
            Pointer.MouseButton = button => button == 0 && held;
            Pointer.Position = () => position;
            for (int attempt = 0; attempt < 35; attempt++)
            {
                var screen = camera.WorldToScreenPoint(avatar.transform.position);
                Vector3 center = new Vector3(Screen.width * .5f, Screen.height * .5f, screen.z);
                Vector3 delta = center - screen; delta.z = 0;
                if (delta.magnitude < 24) break;
                delta = Vector3.ClampMagnitude(delta, Screen.width * .28f);
                position = center; position.z = 0; held = down = true;
                yield return null; down = false;
                Vector3 origin = position;
                for (int step = 1; step <= 8; step++)
                { position = origin + delta * (step / 8f); yield return null; }
                held = false; up = true; yield return null; up = false;
                for (int settle = 0; settle < 8; settle++) yield return null;
            }
            var viewport = camera.WorldToViewportPoint(avatar.transform.position);
            Require(viewport.z > 0 && viewport.x > .2f && viewport.x < .8f && viewport.y > .2f && viewport.y < .8f,
                "Injected native camera drags reveal the actual flight region: " + viewport);
        }
        finally
        {
            Pointer.MouseButtonDown = oldDown; Pointer.MouseButtonUp = oldUp;
            Pointer.MouseButton = oldHeld; Pointer.Position = oldPosition;
        }
    }

    public static void VerifyRestored(OfficialMainlineMapRuntime runtime)
    {
        foreach (string key in new[] { "ChickFly", "ChickFly2" })
            Require((int)Call(runtime, "GetStoryPlayCount", key) == 1 && (bool)Call(runtime, "HasStory", key),
                "Cold map reopen restores exactly one authored flight completion: " + key);
        Require((bool)Call(runtime, "IsMapLogicEntityDestroyed", 303) && (bool)Call(runtime, "IsMapLogicEntityDestroyed", 403),
            "Cold reopen restores both authored placed chick removals");
        Require(Read(runtime, "nativeStoryNpcs") == null, "Cold reopening a completed map creates no temporary flight actors");
        Debug.Log("MAP10_CHICK_FLIGHTS_RESTORE_PASSED");
    }
}
