using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.HomeExperienceUI;
using Zjcs.Offline.World;
using Zjcs.Offline.World.NativeCamera;
using Zjcs.Offline.World.MapGridVisibility;
using Zjcs.Presentation.World;
using Zjcs.Official.World.NativeTerrain.Common;

public static class Map10SavingChickValidation
{
    const BindingFlags Flags = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic;
    static object Read(object owner, string name) => owner.GetType().GetField(name, Flags).GetValue(owner);
    static object Call(object owner, string name, params object[] args) => owner.GetType().GetMethods(Flags)
        .Single(method => method.Name == name && !method.ContainsGenericParameters && method.GetParameters().Length == args.Length
            && method.GetParameters().Select((parameter, index) => args[index] == null || parameter.ParameterType.IsInstanceOfType(args[index])).All(value => value))
        .Invoke(owner, args);
    static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); }
    static object retiredNpcAssets, retiredNpcAppearance, retiredFeileAppearance, owningNpcScope;
    static string work => Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");

    public static IEnumerator Check(OfficialMainlineMapRuntime runtime)
    {
        Require(runtime.AutoStartPaused && !(bool)Read(runtime, "storyRunning"), "Isolate the rescue from unrelated automatic guides");
        var profile = (OfflineMainlineProgressSession)Read(runtime, "progressionSave");
        var entities = ((IDictionary)Read(runtime, "mapEntities")).Values.Cast<object>().ToArray();
        var ui = (OfficialWorldUiRenderer)Read(Read(runtime, "hud"), "ui");
        // This scenario verifies the rescue, not the whole preceding campaign.
        // Seed only its region prerequisites in this run's isolated profile.
        long requiredExperience = OfflineHomeExperienceConfiguration.LoadDefault().CreateTables().LevelExpParser.GetExp(1, 3);
        var growth = (OfflineCharacterProgressionService)Read(runtime, "progression");
        if (profile.Save.Player.Experience < requiredExperience)
            Require(growth.AwardExperience(requiredExperience - profile.Save.Player.Experience,
                "saving-chick-validation:region-level").IsApplied,
                "Prepare the isolated region-one prerequisites through the actual experience service");
        Require(profile.Save.Player.Level >= 3, "The actual experience service supplies region-one's player level");
        foreach (var entity in entities.Where(entity => (int)Read(entity, "Region") == 0)) Call(runtime, "CompleteEntity", entity);
        foreach (var entity in entities.Where(entity => (int)Read(entity, "Region") == 1 && (int)Read(entity, "TypeId") != 4))
            Call(runtime, "CompleteEntity", entity);
        Call(runtime, "RefreshEntityActivity");
        var regions = Read(runtime, "regions");
        Require((bool)Call(regions, "IsRegionAccessible", 1), "The source region-one access condition is met");
        Require(!(bool)Call(regions, "IsRegionAccessible", 4), "The distant preview region remains inaccessible");
        var visibility = (OfflineMapGridVisibility)Read(runtime, "mapGridVisibility");
        Require(!visibility.IsVisible(new Pos2d(34, 37)), "The original rescue preview starts beneath actual fog");
        var chick = entities.Single(entity => (int)Read(entity, "EntityClassId") == 8417 && (int)Read(entity, "Region") == 1);
        var resolved = (Map10RuntimeMapTalkEntry)Call(runtime, "ResolveMapTalk", chick, 1);
        Require(resolved != null && resolved.TalkId == "SavingChick", "The actual placed NPC resolves the original rescue story");
        var navigation = Read(runtime, "navigation");
        var chickGrid = (MapGridPoint)Read(chick, "Grid");
        yield return null; // Publish the committed player snapshot before requesting navigation.
        var shared = Read(runtime, "mainlineSharedWorld");
        Require(!(bool)Call(shared, "HasNavigationStage", 109),
            "The completed first-battle monster is removed from the actual shared world");
        var origin = (MapGridPoint)Read(navigation, "currentGrid");
        bool reached = false;
        foreach (var target in new[] { new MapGridPoint(chickGrid.X - 1, chickGrid.Y), new MapGridPoint(chickGrid.X, chickGrid.Y - 1),
            new MapGridPoint(chickGrid.X + 1, chickGrid.Y), new MapGridPoint(chickGrid.X, chickGrid.Y + 1) })
        {
            var path = PlanVisibleApproach(runtime, shared, regions, origin, target);
            if (path == null || path.Length < 2 || path[path.Length - 1][0] != target.X || path[path.Length - 1][1] != target.Y) continue;
            foreach (var step in path.Skip(1))
            {
                // The oracle plans geometry only. Every actual step still uses
                // the production player's visibility-limited movement entry.
                Require((bool)Call(navigation, "StartMovement", new MapGridPoint(step[0], step[1]), null),
                    "Actual player navigation accepts the next revealed waypoint " + step[0] + "," + step[1]);
                float travelDeadline = Time.realtimeSinceStartup + 15;
                while (Read(navigation, "movementPath") != null)
                {
                    Require(Time.realtimeSinceStartup < travelDeadline, "The player reaches the revealed waypoint");
                    yield return null;
                }
                var current = (MapGridPoint)Read(navigation, "currentGrid");
                Require(current.X == step[0] && current.Y == step[1], "Production movement reaches its exact waypoint");
                yield return null;
            }
            reached = true; break;
        }
        Require(reached, "Actual navigation reaches an original chick interaction offset through revealed waypoints");
        Call(runtime, "RefreshEntityActivity");
        Require((bool)Call(navigation, "StartMovement", chickGrid, chick), "The actual placed chick accepts the player's interaction");
        float deadline = Time.realtimeSinceStartup + 90;
        while ((string)Read(runtime, "activeStoryRootKey") != "SavingChick")
        {
            Require(Time.realtimeSinceStartup < deadline, "Actual navigation starts the placed chick story");
            yield return null;
        }
        Debug.Log("MAP10_SAVING_CHICK_TRIGGER_PASSED");
        bool sawFirstDialogue = false, sawSecondDialogue = false, sawPreview = false, sawMovingChick = false;
        Vector3 firstChickPosition = default;
        float travel = 0;
        bool sourceMovementStopped = false, sourceRunSeen = false, sourceRunRestored = false, sourceDirectionRestored = false;
        Pos2d sourceDestination = default;
        bool capturedRun = false, sawFeileRoot = false, sawFeileModel = false;
        Zjcs.Official.EntityLifecycle.MyEntity sourceActor = null;
        int dialogueTransitions = 0;
        string previousLine = null;
        deadline = Time.realtimeSinceStartup + 120;
        while ((int)Call(runtime, "GetStoryPlayCount", "SavingChick") == 0)
        {
            Require(Time.realtimeSinceStartup < deadline && (bool)Read(runtime, "storyRunning"),
                "The full authored rescue graph reaches its finish; active=" + Read(runtime, "activeStoryRootKey"));
            if (visibility.IsVisible(new Pos2d(34, 37))) sawPreview = true;
            var actors = (Dictionary<int, GameObject>)Read(runtime, "storyEntities");
            if (actors.TryGetValue(63, out var feile) && feile)
            {
                var scope = (NativeStoryNpcScope)Read(runtime, "nativeStoryNpcs");
                var actor = feile.GetComponent<Zjcs.Official.EntityLifecycle.MyEntity>();
                Require(actor && actor.myStarted && actor.ClassId == 8402 && actor.Id.ContainerId == -1
                    && ReferenceEquals(scope.MyContainer.MyClientStoryNPCEntityHandler.GetClientEntity(8402), actor),
                    "The original exclusive handler owns the complete current FeiLe root");
                sawFeileRoot = true; retiredFeileAppearance = Read(runtime, "nativeFeileAppearance");
                var model = feile.GetComponentInChildren<Spine.Unity.SkeletonMecanim>(true);
                if (!sawFeileModel && model && model.valid)
                {
                    Require(model.Skeleton.Data.Animations.Count >= 945 && feile.GetComponentInChildren<Animator>(true),
                        "FeiLe's actual native display, complete skeleton and original animator are live");
                    sawFeileModel = true;
                }
            }
            if (actors.TryGetValue(67, out var moving) && moving)
            {
                if (!sawMovingChick)
                {
                    firstChickPosition = moving.transform.position; sawMovingChick = true;
                    owningNpcScope = Read(runtime, "nativeStoryNpcs");
                    retiredNpcAssets = Member(owningNpcScope, "Assets");
                    retiredNpcAppearance = Read(runtime, "nativeStoryNpcAppearance");
                    sourceActor = moving.GetComponent<Zjcs.Official.EntityLifecycle.MyEntity>();
                    Require(sourceActor && sourceActor.myStarted && sourceActor.Id.ContainerId == -1 && sourceActor.Id.EntityId < 0,
                        "The rescued NPC is created and started by the original exclusive entity handler");
                    Require(sourceActor.GetComponent<Zjcs.Official.EntityWorldInput.WorldWillBeFollowerEntityInput>()
                        && sourceActor.GetComponent<Zjcs.Official.EntityMapViews.MyWorldNpc>() && sourceActor.Components.Count >= 10,
                        "The actual current chick root keeps its original NPC components");
                    var movement = moving.GetComponent<Zjcs.Official.EntityClientComponents.MoveAgent>();
                    Require(movement, "The rescue keeps the source MoveAgent on its complete native root");
                }
                var activeMovement = moving.GetComponent<Zjcs.Official.EntityClientComponents.MoveAgent>();
                if (!sourceRunSeen && activeMovement.IsMoving)
                {
                    var animator = moving.GetComponentInChildren<Animator>(true);
                    Require(animator && animator.GetBool("run"), "The authored movement starts the exact original run playable");
                    sourceRunSeen = true;
                    activeMovement.OnStopMove += _ => {
                        sourceMovementStopped = true;
                        sourceDestination = sourceActor.myGridTransform.GetClientGrid();
                        sourceRunRestored = !animator.GetBool("run");
                        sourceDirectionRestored = !sourceActor.myGridTransform.GetVisualFlipX();
                    };
                }
                travel = Mathf.Max(travel, Vector3.Distance(firstChickPosition, moving.transform.position));
                if (!capturedRun && travel > 1)
                {
                    capturedRun = true;
                    yield return new WaitForEndOfFrame();
                    ScreenCapture.CaptureScreenshot(Path.Combine(work, "saving-chick-native-run.png"));
                    yield return new WaitForEndOfFrame();
                }
            }
            if ((bool)Read(runtime, "dialogueWaiting") && !(bool)Read(runtime, "dialogueContentSwitchWaiting"))
            {
                var lines = (Map10RuntimeDialogueLine[])Read(runtime, "dialogueLines");
                int index = (int)Read(runtime, "dialogueLineIndex");
                string text = index < lines.Length ? lines[index].Text : null;
                if (text != null && previousLine != text) { previousLine = text; dialogueTransitions++; }
                var popup = ui.NativeWindows.Find("Story/TalkDialog");
                var next = popup ? popup.transform.Find("NextBtn")?.GetComponent<Button>() : null;
                if (!popup || ui.NativeWindows.Manager.GetWindow("TalkDialog").State != Zjcs.Official.World.Map13MiniMapWindows.PopupWindow.EState.Show
                    || !next || !next.IsActive() || !next.IsInteractable())
                { yield return null; continue; }
                if (popup && !sawFirstDialogue)
                {
                    sawFirstDialogue = true;
                    yield return CaptureTalk(popup, "saving-chick-first-dialogue.png");
                    Require(actors.TryGetValue(63, out var renderedFeile) && renderedFeile, "FeiLe remains present during her original dialogue");
                    var camera = ((Zjcs.Offline.World.NativeCamera.OfflineWorldCameraSession)Read(runtime, "nativeWorldCamera")).Rig.Camera;
                    var mesh = renderedFeile.GetComponentInChildren<Spine.Unity.SkeletonMecanim>(true).GetComponent<MeshRenderer>();
                    Vector3 viewport = camera.WorldToViewportPoint(mesh.bounds.center);
                    Require(viewport.z > 0 && viewport.x > 0 && viewport.x < 1 && viewport.y > 0 && viewport.y < 1,
                        "The original FeiLe display lies inside the actual rendered story camera: " + viewport);
                    Require(UnityEngine.Object.FindObjectsOfType<Zjcs.Official.StorySounds.MyPlayableSound>(true)
                        .Any(sound => sound.SoundEvent != null && sound.SoundEvent.Id == 2315213593u && sound.SoundEvent.PlayingId != 0
                            && ReferenceEquals(sound.SoundEvent.InstanceHost, Zjcs.Offline.BattleNativePlayables.OfflineBattleWwiseRuntime.WindowSoundHost())),
                        "The exact source PinkFlash event uses the original native map sound engine and returns a playing identity");
                    yield return new WaitForEndOfFrame();
                    ScreenCapture.CaptureScreenshot(Path.Combine(work, "saving-chick-native-feile.png"));
                    yield return new WaitForEndOfFrame();
                }
                if (popup && sawPreview && !sawSecondDialogue)
                {
                    sawSecondDialogue = true;
                    yield return CaptureTalk(popup, "saving-chick-return-dialogue.png");
                }
                next.onClick.Invoke();
            }
            yield return null;
        }
        Require(sawFirstDialogue && sawSecondDialogue && sawPreview && dialogueTransitions >= 2,
            "The actual rescue presents both dialogue groups and reveals its authored destination");
        Require(sawMovingChick && travel > .5f, "The real rescued chick visibly travels along its authored route");
        Require(sourceRunSeen && sourceMovementStopped && sourceDestination == new Pos2d(44, 28)
            && sourceRunRestored && sourceDirectionRestored && capturedRun,
            "Original movement reaches the authored endpoint, restores run and facing before exclusive NPC removal");
        Require(sawFeileRoot && sawFeileModel, "The rescue uses the full current original FeiLe entity and display");
        Debug.Log("MAP10_SAVING_CHICK_NATIVE_FEILE_PASSED");
        Debug.Log("MAP10_SAVING_CHICK_NATIVE_MOVE_PASSED");
        Require(!(bool)Read(runtime, "storyRunning") && (int)Call(runtime, "GetStoryPlayCount", "SavingChick") == 1,
            "Only the source finish records exactly one rescue completion");
        Require(ui.NativeWindows.SceneUi.MainCanvasGroup.alpha == 1 && (bool)Call(runtime, "AreStoryWindowsClosed"),
            "The full rescue releases its source UI, masks and windows");
        Require(!(bool)Call(regions, "IsRegionAccessible", 4), "Preview visibility does not bypass the later region's access rules");
        Require(((Dictionary<int, GameObject>)Read(runtime, "storyEntities")).Count == 0,
            "Rescue completion releases its temporary original NPC displays");
        Require(ReferenceEquals(owningNpcScope, Read(runtime, "nativeStoryNpcs")),
            "The source exclusive entity handler and its identity counter retain map lifetime");
        Debug.Log("MAP10_SAVING_CHICK_FULL_GRAPH_PASSED");
    }

    static IEnumerator CaptureTalk(GameObject popup, string file)
    {
        // Observe the rendered show/portrait/typewriter state before advancing.
        yield return new WaitForSeconds(.65f);
        var text = popup.transform.Find("Content/CharacterAndTalkContent/TalkContent/TalkText").GetComponent<TMPro.TMP_Text>();
        float deadline = Time.realtimeSinceStartup + 10;
        while (!text.gameObject.activeInHierarchy || string.IsNullOrWhiteSpace(text.text) || text.maxVisibleCharacters == 0)
        { Require(Time.realtimeSinceStartup < deadline, "The real rescue dialogue displays its authored text"); yield return null; }
        text.ForceMeshUpdate();
        Require(text.textInfo.characterCount > 0 && text.canvasRenderer.GetInheritedAlpha() > .5f,
            "The actual rescue text has visible glyphs and opacity");
        var canvas = text.canvas.rootCanvas;
        Vector2 position = RectTransformUtility.WorldToScreenPoint(canvas.renderMode == RenderMode.ScreenSpaceOverlay ? null : canvas.worldCamera,
            text.rectTransform.TransformPoint(text.rectTransform.rect.center));
        Require(position.x >= 0 && position.x <= Screen.width && position.y >= 0 && position.y <= Screen.height,
            "The actual rescue text lies inside the rendered screen: " + position);
        yield return new WaitForEndOfFrame();
        ScreenCapture.CaptureScreenshot(Path.Combine(work, file));
        yield return new WaitForEndOfFrame();
    }

    static object Member(object owner, string name) => owner.GetType().GetProperty(name)?.GetValue(owner)
        ?? owner.GetType().GetField(name, Flags)?.GetValue(owner);
    static int[][] PlanVisibleApproach(OfficialMainlineMapRuntime runtime, object world, object regions,
        MapGridPoint start, MapGridPoint target)
    {
        var assemblies = Member(world, "Assemblies");
        Type Pos = (Type)Call(assemblies, "CommonType", "Pos2d");
        Type Mover = (Type)Call(assemblies, "CommonType", "GridMoverComponent");
        Type Ground = (Type)Call(assemblies, "CommonType", "GridGroundComponent");
        var character = Member(world, "ClientCharacter");
        var root = Member(Member(world, "Root"), "Root");
        var mover = Call(character, "GetComponent", Mover);
        var ground = Call(root, "GetComponent", Ground);
        var builder = mover.GetType().GetMethod("CreatePathBuilder", new[] { Pos, Pos, typeof(int) }).Invoke(mover,
            new[] { Activator.CreateInstance(Pos, start.X, start.Y), Activator.CreateInstance(Pos, target.X, target.Y), (object)0 });
        Call(builder, "WithPreciseTarget", true);
        var handlerType = builder.GetType().Assembly.GetType("AStar.DefaultAStarMovableHandler", true);
        var handler = Activator.CreateInstance(handlerType, ground);
        var predicate = handlerType.GetProperty("CanStand");
        var oracle = new AccessibleGround { Runtime = runtime, Regions = regions };
        predicate.SetValue(handler, Delegate.CreateDelegate(predicate.PropertyType, oracle,
            typeof(AccessibleGround).GetMethod("Check").MakeGenericMethod(Pos)));
        var path = (IEnumerable)Call(ground, "FindPath", Call(builder, "Build"), handler);
        return path?.Cast<object>().Select(point => new[] { (int)Member(point, "X"), (int)Member(point, "Y") }).ToArray();
    }
    sealed class AccessibleGround
    {
        public OfficialMainlineMapRuntime Runtime;
        public object Regions;
        public bool Check<T>(T point)
        {
            int region = (int)Call(Runtime, "QueryMap13StoryRegion", new MapGridPoint((int)Member(point, "X"), (int)Member(point, "Y")));
            return region >= 0 && (bool)Call(Regions, "IsRegionAccessible", region);
        }
    }

    public static void VerifyRestored(OfficialMainlineMapRuntime runtime)
    {
        Require((int)Call(runtime, "GetStoryPlayCount", "SavingChick") == 1 && (bool)Call(runtime, "HasStory", "SavingChick"),
            "Cold map reopen restores exactly one completed rescue");
        Require(((OfflineMapGridVisibility)Read(runtime, "mapGridVisibility")).IsVisible(new Pos2d(34, 37)),
            "Cold reopen restores the rescue's actual fog visibility");
        Require(retiredNpcAssets != null && (int)Member(retiredNpcAssets, "OpenHandles") == 0
            && (int)Member(retiredNpcAppearance, "OpenAssetHandles") == 0 && (int)Member(retiredNpcAppearance, "OpenTextureHandles") == 0,
            "Map exit releases the original NPC root, texture and appearance resource leases");
        Require(retiredFeileAppearance != null && (int)Member(retiredFeileAppearance, "OpenAssetHandles") == 0
            && (int)Member(retiredFeileAppearance, "OpenTextureHandles") == 0,
            "Map exit releases FeiLe's independent original appearance catalog before their shared material manager");
        Debug.Log("MAP10_SAVING_CHICK_RESTORE_PASSED");
    }
}
