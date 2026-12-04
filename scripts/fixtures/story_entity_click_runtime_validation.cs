using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using UnityEditor;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Presentation.World;
using Zjcs.Offline.World;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Official.StoryMasks;
using Zjcs.Official.StoryNodes;
using Zjcs.Offline.Story;

[InitializeOnLoad]
public static class StoryEntityClickRuntimeValidation
{
    const string Active = "Zjcs.StoryEntityClickValidation.Active";
    const BindingFlags Private = BindingFlags.Instance | BindingFlags.NonPublic;
    static StoryEntityClickRuntimeValidation()
    {
        EditorApplication.playModeStateChanged += state =>
        {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Active, false))
                new GameObject("Isolated original entity-click guide").AddComponent<Runner>();
        };
    }
    public static void Run() { SessionState.SetBool(Active, true); EditorApplication.EnterPlaymode(); }
    static object Read(object value, string name) => NativeMap14SharedPrefabs.Get(value, name);
    static object Get(object value, string name) => value.GetType().GetField(name, Private).GetValue(value);
    static void Set(object value, string name, object data) => value.GetType().GetField(name, Private).SetValue(value, data);
    static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); }
    static Map10RuntimeStoryPort Port(string name, int id) => new Map10RuntimeStoryPort
        { name = name, connections = new[] { new Map10RuntimeStoryConnection { nodeId = id } } };

    public sealed class Runner : MonoBehaviour
    {
        IEnumerator Start()
        {
            Application.runInBackground = true; AudioListener.volume = 0;
            IEnumerator test = Check();
            while (true)
            {
                bool more;
                try { more = test.MoveNext(); }
                catch (Exception error) { Debug.LogException(error); SessionState.SetBool(Active, false); EditorApplication.Exit(1); yield break; }
                if (!more) break;
                yield return test.Current;
            }
            Debug.Log("STORY_ENTITY_CLICK_RUNTIME_PASSED"); SessionState.SetBool(Active, false); EditorApplication.Exit(0);
        }

        IEnumerator Check()
        {
            var camera = new GameObject("MainCamera").AddComponent<Camera>(); camera.tag = "MainCamera";
            camera.orthographic = true; camera.orthographicSize = 6;
            camera.clearFlags = CameraClearFlags.SolidColor; camera.backgroundColor = Color.white;
            var texture = new RenderTexture(608, 1080, 24); texture.Create(); camera.targetTexture = texture;
            var canvasObject = new GameObject("Native mask canvas", typeof(RectTransform), typeof(Canvas), typeof(CanvasScaler), typeof(GraphicRaycaster));
            var canvas = canvasObject.GetComponent<Canvas>(); canvas.renderMode = RenderMode.ScreenSpaceCamera; canvas.worldCamera = camera; canvas.planeDistance = 10;
            var scaler = canvasObject.GetComponent<CanvasScaler>(); scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize; scaler.referenceResolution = new Vector2(1080, 1920);
            var events = new GameObject("Isolated event system").AddComponent<EventSystem>();
            var hostObject = new GameObject("Production entity click adapter"); hostObject.SetActive(false);
            var runtime = hostObject.AddComponent<OfficialMainlineMapRuntime>();
            typeof(OfficialMainlineMapRuntime).GetMethod("InitializeModules", Private).Invoke(runtime, null);
            var view = hostObject.AddComponent<OfficialMap10EntityView>();
            Set(runtime, "entityView", view); Set(runtime, "avatar", hostObject); Set(runtime, "worldCamera", camera);
            var map = new GameObject("Original map root"); map.transform.position = new Vector3(7, 11, 0); Set(runtime, "mapRoot", map.transform);
            var masks = NativeStoryMaskHost.Create(canvas.transform); Set(runtime, "storyMasks", masks);
            Set(runtime, "storyUi", new StoryUiModule(_ => null, new StoryNodeRegisterMgr(), masks.Manager));
            int next = -1; Set(runtime, "storyResume", (Action<int>)(id => next = id));
            var catalog = Resources.Load<NativeMap14SharedAssemblyCatalog>("Map14/Native/shared-assembly-catalog");
            using (var world = new MainlineSharedWorld(catalog, 10, 20))
            {
                IEnumerator load = world.LoadClient(_ => 1); while (load.MoveNext()) yield return null;
                Set(runtime, "mainlineSharedWorld", world);
                object Component(object entity, string name) => entity.GetType().GetMethod("GetComponent", new[] { typeof(Type) })
                    .Invoke(entity, new object[] { world.Assemblies.CommonType(name) });
                var records = (IDictionary)Get(runtime, "mapEntities");
                var displays = (IDictionary)Get(view, "entityObjects");
                Type recordType = typeof(OfficialMainlineMapRuntime).GetNestedType("Map10RuntimeEntity", BindingFlags.NonPublic);
                foreach (DictionaryEntry pair in (IDictionary)Read(world.Root.Container, "EntityDict"))
                {
                    int id = world.GetPlacementId(Read(pair.Value, "Id")); if (id <= 0) continue;
                    records.Add(id, JsonUtility.FromJson("{\"PlacementId\":" + id + "}", recordType));
                    var display = new GameObject("Display identity " + id); display.transform.SetParent(hostObject.transform);
                    object grid = Component(pair.Value, "GridTransformComponent");
                    if (grid != null)
                    {
                        object ground = Read(grid, "GridGround"), pos = Read(grid, "Pos");
                        display.transform.position = map.transform.position + (Vector3)ground.GetType().GetMethod("GridToPos", new[] { pos.GetType() }).Invoke(ground, new[] { pos });
                    }
                    displays.Add(id, display);
                }
                object navigation = Get(runtime, "navigation");
                var currentGrid = navigation.GetType().GetField("currentGrid"); currentGrid.SetValue(navigation, new MapGridPoint(23, 22));
                var nearest = new Map10RuntimeStoryNode { id = 16, type = "GetNearestEntityNode", sourceJson = "{\"MapClassId\":10,\"RegionId\":0,\"EntityType\":101}" };
                var node = new Map10RuntimeStoryNode { id = 17, type = "ClickMapEntityNode", sourceJson = "{\"Scale\":{\"x\":1,\"y\":1,\"z\":1},\"mIsCheckInteractiveRange\":1}", ports = new[] { Port("Entity", 16), Port("Exit", 13) } };
                var graph = new Map10RuntimeStory { key = "FirstBattle", nodes = new[] { nearest, node } };
                var selected = typeof(OfficialMainlineMapRuntime).GetMethod("ResolveNearestStoryEntity", Private).Invoke(runtime, new object[] { nearest });
                object original = typeof(OfficialMainlineMapRuntime).GetMethod("OriginalStoryEntity", Private).Invoke(runtime, new[] { Read(selected, "PlacementId") });
                // The isolated snapshot has not started the full player world.
                // Run the original grid component's lifecycle to build its body.
                object targetGrid = Component(original, "GridTransformComponent");
                targetGrid.GetType().GetMethod("Awake").Invoke(targetGrid, null);
                Require(((IList)Read(targetGrid, "RangeList")).Count > 0, "Original grid lifecycle builds the target body range");
                object stage = Component(original, "WorldStageComponent");
                var range = (IList)Read(Read(stage, "Info"), "InteractiveRange");
                object origin = Read(Component(original, "GridTransformComponent"), "Pos");
                Require(range.Count > 0, "Original first battle has configured interaction range");
                var inside = new MapGridPoint((int)Read(origin, "X") + (int)Read(range[0], "X"), (int)Read(origin, "Y") + (int)Read(range[0], "Y"));
                var outside = new MapGridPoint(-100, -100);
                var method = typeof(OfficialMainlineMapRuntime).GetMethod("WaitForStoryEntityClick", Private);
                var wait = (IEnumerator)method.Invoke(runtime, new object[] { graph, node });
                Require(wait.MoveNext() && next == -1 && masks.Manager.EnableRectMask, "Production guide waits for a click under the original mask");
                yield return null; yield return null;
                var graphic = masks.GetComponentInChildren<StoryMaskGraphic>(true);
                var bridge = (IEnumerator)typeof(StoryMaskGraphic).GetMethod("WaitToCloseFullMask", Private).Invoke(graphic, new object[] { true });
                bridge.MoveNext(); bridge.MoveNext(); Canvas.ForceUpdateCanvases(); camera.Render();
                var hits = new List<RaycastResult>();
                Vector2 center = camera.WorldToScreenPoint(((GameObject)displays[Read(selected, "PlacementId")]).transform.position);
                events.RaycastAll(new PointerEventData(events) { position = center }, hits);
                Require(hits.Count == 0, "Native body mask permits the target click");
                hits.Clear(); events.RaycastAll(new PointerEventData(events) { position = new Vector2(8, 8) }, hits);
                Require(hits.Count > 0 && hits[0].gameObject == graphic.gameObject, "Native body mask blocks clicks outside the target");
                var pixels = new Texture2D(608, 1080, TextureFormat.RGBA32, false); RenderTexture.active = texture;
                pixels.ReadPixels(new Rect(0, 0, 608, 1080), 0, 0); pixels.Apply();
                File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "entity-click-mask.png"), pixels.EncodeToPNG());
                var eventField = navigation.GetType().GetField("EntityClickSucceeded", Private);
                var notification = (Action)eventField.GetValue(navigation); Require(notification != null, "Subscribe to actual entity success event");
                currentGrid.SetValue(navigation, outside); notification(); Require(wait.MoveNext(), "Original stage rejects a click outside its range");
                currentGrid.SetValue(navigation, inside); Require(wait.MoveNext(), "Moving into the actual range is insufficient without a click");
                notification(); Require(!wait.MoveNext() && next == 13 && !masks.Manager.EnableRectMask, "Accepted click hands the story to WaitEnterGame");
                yield return null;
                Require(eventField.GetValue(navigation) == null && map.transform.childCount == 0, "Success releases subscription and anchor");
                next = -1; wait = (IEnumerator)method.Invoke(runtime, new object[] { graph, node }); Require(wait.MoveNext(), "New guide waits independently");
                (wait as IDisposable).Dispose(); yield return null;
                Require(next == -1 && eventField.GetValue(navigation) == null && !masks.Manager.EnableRectMask && map.transform.childCount == 0, "Cancellation cleans all guide state without continuation");
                node.sourceJson = "{\"Scale\":{\"x\":1,\"y\":1,\"z\":1},\"mIsCheckInteractiveRange\":0}";
                wait = (IEnumerator)method.Invoke(runtime, new object[] { graph, node }); Require(wait.MoveNext(), "Range-disabled guide still waits for a click");
                currentGrid.SetValue(navigation, outside); ((Action)eventField.GetValue(navigation))();
                Require(!wait.MoveNext() && next == 13, "Original range-disabled branch accepts the success notification immediately");
                Set(runtime, "mainlineSharedWorld", null);
                Destroy(pixels);
            }
            camera.targetTexture = null; RenderTexture.active = null; texture.Release(); Destroy(texture);
            Destroy(hostObject); Destroy(map); Destroy(masks.gameObject); Destroy(canvasObject); Destroy(events.gameObject); Destroy(camera.gameObject);
        }
    }
}
