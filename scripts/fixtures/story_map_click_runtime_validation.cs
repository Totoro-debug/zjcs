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
using Zjcs.Presentation.Combat;
using Zjcs.Official.StoryMasks;
using Zjcs.Official.StoryNodes;
using Zjcs.Offline.Story;

[InitializeOnLoad]
public static class StoryMapClickRuntimeValidation
{
    const string Active = "Zjcs.StoryMapClickValidation.Active";
    static StoryMapClickRuntimeValidation()
    {
        EditorApplication.playModeStateChanged += state =>
        {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Active, false))
                new GameObject("Isolated official map-click guide").AddComponent<Runner>();
        };
    }
    public static void Run() { SessionState.SetBool(Active, true); EditorApplication.EnterPlaymode(); }
    const BindingFlags Private = BindingFlags.Instance | BindingFlags.NonPublic;
    static void Set(object value, string name, object data) => value.GetType().GetField(name, Private).SetValue(value, data);
    static object Get(object value, string name) => value.GetType().GetField(name, Private).GetValue(value);
    static void Require(bool condition, string message) { if (!condition) throw new InvalidOperationException(message); }

    public sealed class Runner : MonoBehaviour
    {
        IEnumerator Start()
        {
            Application.runInBackground = true; AudioListener.volume = 0;
            var test = Check();
            while (true)
            {
                bool more;
                try { more = test.MoveNext(); }
                catch (Exception error) { Debug.LogException(error); SessionState.SetBool(Active, false); EditorApplication.Exit(1); yield break; }
                if (!more) break;
                yield return test.Current;
            }
            SessionState.SetBool(Active, false);
            Debug.Log("STORY_MAP_CLICK_RUNTIME_PASSED"); EditorApplication.Exit(0);
        }

        IEnumerator Check()
        {
            var camera = new GameObject("MainCamera").AddComponent<Camera>();
            camera.tag = "MainCamera"; camera.orthographic = true; camera.orthographicSize = 960;
            camera.transform.position = new Vector3(540, 960, -20);
            camera.clearFlags = CameraClearFlags.SolidColor; camera.backgroundColor = Color.white;
            var texture = new RenderTexture(608, 1080, 24); texture.Create(); camera.targetTexture = texture;
            var canvasObject = new GameObject("Official mask test canvas", typeof(RectTransform), typeof(Canvas), typeof(CanvasScaler), typeof(GraphicRaycaster));
            var canvas = canvasObject.GetComponent<Canvas>(); canvas.renderMode = RenderMode.WorldSpace; canvas.worldCamera = camera;
            var rect = (RectTransform)canvasObject.transform; rect.pivot = Vector2.zero; rect.sizeDelta = new Vector2(1080, 1920);
            var events = new GameObject("Isolated event system").AddComponent<EventSystem>();
            var runtime = new GameObject("Production map click adapter").AddComponent<OfficialMainlineMapRuntime>();
            var world = new GameObject("Map grid frame");
            Set(runtime, "mapRoot", world.transform);
            Set(runtime, "mapGridProjection", new PlanarGridProjection(world.transform, new Vector3(517, 938, 0)));
            var masks = NativeStoryMaskHost.Create(canvas.transform);
            Set(runtime, "storyMasks", masks);
            Set(runtime, "storyUi", new StoryUiModule(_ => null, new StoryNodeRegisterMgr(), masks.Manager));
            int next = -1;
            Set(runtime, "storyResume", (Action<int>)(value => next = value));
            var node = new Map10RuntimeStoryNode { id = 8, type = "ClickMapPosNode",
                sourceJson = "{\"Pos\":{\"X\":23,\"Y\":22},\"Size\":{\"x\":150,\"y\":150},\"Offset\":{\"x\":0,\"y\":0},\"NeedMask\":1}",
                ports = new[] { new Map10RuntimeStoryPort { name = "Exit", connections = new[] { new Map10RuntimeStoryConnection { nodeId = 10 } } } } };
            var start = typeof(OfficialMainlineMapRuntime).GetMethod("WaitForStoryMapClick", Private);
            var wait = (IEnumerator)start.Invoke(runtime, new object[] { null, node });
            Require(wait.MoveNext() && next == -1 && masks.Manager.EnableRectMask, "Official click node waits under the native rectangle mask");
            yield return null; yield return null;
            // Batch mode does not schedule WaitForEndOfFrame. Verify that exact
            // native bridge explicitly before checking its raycast hole/render.
            var graphic = masks.GetComponentInChildren<StoryMaskGraphic>(true);
            var bridge = (IEnumerator)typeof(StoryMaskGraphic).GetMethod("WaitToCloseFullMask", Private).Invoke(graphic, new object[] { true });
            Require(bridge.MoveNext() && !bridge.MoveNext(), "Preserve native first-frame mask bridge");
            Canvas.ForceUpdateCanvases(); camera.Render();
            var hits = new List<RaycastResult>();
            Vector2 center = camera.WorldToScreenPoint(new Vector3(540, 960, 0));
            events.RaycastAll(new PointerEventData(events) { position = center }, hits);
            Require(hits.Count == 0, "Native hole lets the map pointer through at the original target");
            hits.Clear(); events.RaycastAll(new PointerEventData(events) { position = new Vector2(8, 540) }, hits);
            Require(hits.Count > 0 && hits[0].gameObject == graphic.gameObject, "Native mask blocks the surrounding map");
            Require(wait.MoveNext() && next == -1, "Rendering and elapsed frames do not advance the story");
            var pixels = new Texture2D(608, 1080, TextureFormat.RGBA32, false);
            RenderTexture.active = texture; pixels.ReadPixels(new Rect(0, 0, 608, 1080), 0, 0); pixels.Apply();
            File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "map-click-mask.png"), pixels.EncodeToPNG());
            var navigation = Get(runtime, "navigation");
            var eventField = navigation.GetType().GetField("MoveClickSucceeded", Private);
            var notification = (Action)eventField.GetValue(navigation);
            Require(notification != null, "Production adapter subscribes to the shared navigation success event");
            notification();
            Require(eventField.GetValue(navigation) == null && !masks.Manager.EnableRectMask, "Success immediately unsubscribes and closes the native mask");
            Require(!wait.MoveNext() && next == 10, "Successful movement advances to the original movement-wait node");
            yield return null;
            Require(world.transform.childCount == 0 && !(bool)Get(runtime, "storyWaitingForMapClick"), "Completion destroys the original temporary guide anchor");
            next = -1; wait = (IEnumerator)start.Invoke(runtime, new object[] { null, node });
            Require(wait.MoveNext(), "A second invocation waits independently");
            (wait as IDisposable).Dispose(); yield return null;
            Require(next == -1 && eventField.GetValue(navigation) == null && !masks.Manager.EnableRectMask && world.transform.childCount == 0,
                "Cancellation releases the listener, mask and anchor without continuing the story");
            camera.targetTexture = null; RenderTexture.active = null;
            Destroy(pixels); texture.Release(); Destroy(texture); Destroy(masks.gameObject); Destroy(canvasObject); Destroy(world);
            Destroy(runtime.gameObject); Destroy(events.gameObject); Destroy(camera.gameObject);
        }
    }
}
