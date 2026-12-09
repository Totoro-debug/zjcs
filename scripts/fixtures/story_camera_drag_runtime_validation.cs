using System;
using System.Collections;
using System.IO;
using System.Linq;
using System.Reflection;
using Newtonsoft.Json.Linq;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Presentation.World;
using Zjcs.Offline.World.NativeCamera;
using Input = Zjcs.Official.HomeCamera.CameraPointerInput;

public static class StoryCameraDragRuntimeValidation
{
    const BindingFlags Private = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic;
    static object Field(object owner, string name) => owner.GetType().GetField(name, Private).GetValue(owner);
    static object Call(object owner, string name, params object[] args) => owner.GetType().GetMethod(name, Private).Invoke(owner, args);
    static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); }

    public static IEnumerator Check(OfficialMainlineMapRuntime runtime)
    {
        float deadline = Time.realtimeSinceStartup + 30;
        Require(!runtime.AutoStartPaused && (int)Call(runtime, "GetStoryPlayCount", "FirstBattle") == 1,
            "The completed first battle leaves the real story scheduler enabled");
        while ((string)Field(runtime, "activeStoryRootKey") != "DragCameraGuide")
        {
            Require(Time.realtimeSinceStartup < deadline,
                "FirstBattle automatically starts DragCameraGuide through its authored conditions; current="
                    + Field(runtime, "activeStoryRootKey"));
            yield return null;
        }
        runtime.AutoStartPaused = true;
        var graph = (Map10RuntimeStory)((IDictionary)Field(runtime, "stories"))["DragCameraGuide"];
        var source = JObject.Parse(Resources.Load<TextAsset>("StoryCameraValidation/island-stories").text);
        var row = source["storyRows"].Single(value => (string)value["StoryName"] == graph.key);
        var projectedGraph = JObject.Parse(graph.graphJson);
        foreach (var property in ((JObject)projectedGraph["nodes"]).Properties())
        foreach (string field in new[] { "position", "Mono", "IsMonoShow" }) ((JObject)property.Value).Remove(field);
        Require(JToken.DeepEquals(projectedGraph["nodes"], source["graphs"][graph.key]["nodes"])
            && graph.order == (int)row["Order"] && graph.maxCount == (int)row["MaxCount"]
            && graph.autoRunOnMeetCondition == ((int)row["AutoRunOnMeetCondition"] != 0),
            "The actual scheduler loads every current gameplay field and original trigger metadata");
        foreach (var group in graph.dialogueGroups)
        foreach (var line in group.Lines)
        {
            var original = source["dialogues"].Single(value => (string)value["StoryName"] == graph.key
                && (int)value["Id"] == group.Id && (int)value["Order"] == line.Order);
            Require(line.RoleId == (int)original["RoleId"] && line.VoiceEventKey == (string)original["VoiceEventKey"]
                && line.Text == (string)source["localization"][$"dialog_{graph.key}_{group.Id}_{line.Order}"],
                "The actual guide retains its original speaker, text, voice and dialogue order");
        }
        Debug.Log("STORY_CAMERA_DRAG_AUTO_START_PASSED");
        while (Field(runtime, "storyCameraDrag") == null)
        {
            Require(Time.realtimeSinceStartup < deadline, "The source camera guide reaches its real drag node");
            if ((bool)Field(runtime, "dialogueWaiting")) NextDialogue();
            yield return null;
        }
        object session = Field(runtime, "storyCameraDrag");
        while (!(bool)session.GetType().GetProperty("PanelReady").GetValue(session))
        {
            Require(Time.realtimeSinceStartup < deadline, "The native camera guide panel opens");
            yield return null;
        }
        for (int frame = 0; frame < 20; frame++) yield return null;
        var npc = ((IDictionary)Field(runtime, "storyEntities"))[52] as GameObject;
        Require(npc && npc.GetComponent<OfficialNativeMapNpcModel>()?.IsReady == true,
            "The authored guide displays the shared native FeiLe NPC");
        Require(ReferenceEquals(Field(runtime, "storyCameraDrag"), session) && !(bool)session.GetType().GetProperty("Completed").GetValue(session),
            "The authored guide stays pending without a real drag");
        ScreenCapture.CaptureScreenshot(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "story-camera-drag-guide.png"));
        yield return new WaitForEndOfFrame();
        var panel = Field(session, "panel");
        object endpoints = Call(panel, "GetStartAndEndPos");
        var start = (RectTransform)endpoints.GetType().GetField("Item1").GetValue(endpoints);
        var end = (RectTransform)endpoints.GetType().GetField("Item2").GetValue(endpoints);
        Vector3 position = RectTransformUtility.WorldToScreenPoint(null, start.position);
        Vector3 target = RectTransformUtility.WorldToScreenPoint(null, end.position);
        bool held = false, down = false, up = false;
        var previousDown = Input.MouseButtonDown;
        var previousUp = Input.MouseButtonUp;
        var previousHeld = Input.MouseButton;
        var previousPosition = Input.Position;
        var camera = ((OfflineWorldCameraSession)Field(runtime, "nativeWorldCamera")).CameraControlBrain;
        Vector3 beforeDrag = camera.GetViewPos();
        float cameraTravel = 0f;
        try
        {
            Input.MouseButtonDown = button => button == 0 && down;
            Input.MouseButtonUp = button => button == 0 && up;
            Input.MouseButton = button => button == 0 && held;
            Input.Position = () => position;
            held = down = true;
            yield return null;
            down = false;
            // A stationary press/release must not finish the guide.
            yield return null; held = false; up = true;
            yield return null; up = false;
            yield return null;
            Require(ReferenceEquals(Field(runtime, "storyCameraDrag"), session), "A stationary click cannot skip the drag guide");
            held = down = true; yield return null; down = false;
            for (int step = 1; step <= 12; step++)
            {
                position = Vector3.Lerp(RectTransformUtility.WorldToScreenPoint(null, start.position), target, step / 12f);
                yield return null;
                cameraTravel = Mathf.Max(cameraTravel, Vector3.Distance(beforeDrag, camera.GetViewPos()));
            }
            held = false; up = true; yield return null; up = false;
            yield return null;
            Require(cameraTravel > .01f, "The guided pointer drag moves the actual world camera");
        }
        finally
        {
            Input.MouseButtonDown = previousDown; Input.MouseButtonUp = previousUp;
            Input.MouseButton = previousHeld; Input.Position = previousPosition;
        }
        deadline = Time.realtimeSinceStartup + 20;
        while ((int)Call(runtime, "GetStoryPlayCount", "DragCameraGuide") == 0)
        {
            Require(Time.realtimeSinceStartup < deadline, "The real drag resumes the source graph through its finish node");
            if ((bool)Field(runtime, "dialogueWaiting")) NextDialogue();
            yield return null;
        }
        Require(Field(runtime, "storyCameraDrag") == null && (int)Call(runtime, "GetStoryPlayCount", "DragCameraGuide") == 1,
            "The guide closes and records exactly one authored completion");
        var module = Field(runtime, "nativeWorldCameraInput");
        int callbacks = ((IDictionary)Field(module, "mSignaturesMatcher")).Count;
        var node = graph.nodes.Single(value => value.type == "GuideDragCameraNode");
        var cancelled = (IEnumerator)Call(runtime, "WaitForStoryCameraDrag", node);
        Require(cancelled.MoveNext(), "Start an independent cancellation probe with the actual authored node");
        Call(runtime, "CancelStoryCameraDrag");
        ((IDisposable)cancelled).Dispose();
        yield return null; yield return null;
        Require(Field(runtime, "storyCameraDrag") == null && ((IDictionary)Field(module, "mSignaturesMatcher")).Count == callbacks,
            "Cancellation releases all guide input subscriptions");
        Debug.Log("STORY_CAMERA_DRAG_RUNTIME_PASSED");
    }

    public static void VerifyRestored(OfficialMainlineMapRuntime runtime)
    {
        Require((int)Call(runtime, "GetStoryPlayCount", "DragCameraGuide") == 1
            && (bool)Call(runtime, "HasStory", "DragCameraGuide")
            && (string)Field(runtime, "activeStoryRootKey") != "DragCameraGuide",
            "Cold reload restores exactly one completed camera guide without replay");
        Debug.Log("STORY_CAMERA_DRAG_RESTORE_PASSED");
    }

    static void NextDialogue()
    {
        var root = GameObject.Find("OfficialMap10UI");
        Require(root, "Original map dialogue root exists");
        var button = root.GetComponentsInChildren<Button>(true).FirstOrDefault(value => value.name == "BtnNext" && value.isActiveAndEnabled);
        if (!button) button = root.GetComponentsInChildren<Button>(true).FirstOrDefault(value => value.name == "NextBtn" && value.isActiveAndEnabled);
        Require(button, "Original map dialogue next button exists");
        button.onClick.Invoke();
    }
}
