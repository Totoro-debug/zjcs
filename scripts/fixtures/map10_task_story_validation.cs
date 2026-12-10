using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.World;
using Zjcs.Presentation.World;

public static class Map10TaskStoryValidation
{
    const BindingFlags Flags = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic;
    static object Read(object owner, string name) => owner.GetType().GetField(name, Flags).GetValue(owner);
    static object Call(object owner, string name, params object[] args) => owner.GetType().GetMethods(Flags)
        .Single(method => method.Name == name && !method.ContainsGenericParameters && method.GetParameters().Length == args.Length
            && method.GetParameters().Select((p, i) => args[i] == null || p.ParameterType.IsInstanceOfType(args[i])).All(value => value))
        .Invoke(owner, args);
    static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); }
    static long experience;
    static int taskAfter;

    static bool Click(Button button)
    {
        if (!button || !button.IsActive() || !button.IsInteractable()) return false;
        var rect = (RectTransform)button.transform; var canvas = button.GetComponentInParent<Canvas>();
        var pointer = new PointerEventData(EventSystem.current) { position = RectTransformUtility.WorldToScreenPoint(
            canvas.renderMode == RenderMode.ScreenSpaceOverlay ? null : canvas.worldCamera, rect.TransformPoint(rect.rect.center)),
            button = PointerEventData.InputButton.Left };
        var hits = new List<RaycastResult>(); EventSystem.current.RaycastAll(pointer, hits);
        if (hits.Count == 0 || ExecuteEvents.GetEventHandler<IPointerClickHandler>(hits[0].gameObject) != button.gameObject) return false;
        ExecuteEvents.Execute(button.gameObject, pointer, ExecuteEvents.pointerDownHandler);
        ExecuteEvents.Execute(button.gameObject, pointer, ExecuteEvents.pointerUpHandler);
        ExecuteEvents.Execute(button.gameObject, pointer, ExecuteEvents.pointerClickHandler);
        return true;
    }
    static GameObject Node(OfficialMainlineMapRuntime runtime, string key) => (GameObject)Call(Read(runtime, "storyUiNodes"), "GetNode", key);

    public static IEnumerator Check(OfficialMainlineMapRuntime runtime)
    {
        Require(runtime.AutoStartPaused && !(bool)Read(runtime, "storyRunning"), "Run task guides after the real first battle and drag guide");
        var profile = (OfflineMainlineProgressSession)Read(runtime, "progressionSave");
        var graphs = (IDictionary)Read(runtime, "stories");
        Require(!(bool)Call(runtime, "CanAutoStartStory", graphs["FirstGetTaskReward"]),
            "The first-task guide cannot start before the original task is completed");
        // Task battle counters are this isolated guide's controlled prerequisites.
        Require(profile.RecordMapBattle(10, 0, 1, "task-guide-validation:second-win").Status != ProgressionResultStatus.InvalidState,
            "Prepare the source task condition through the actual battle progress API");
        if (profile.GetMainlineTaskState(1000, out var taskState).Status != ProgressionResultStatus.Ready || taskState != OfflineMainlineTaskState.Completed)
            profile.RecordMapBattle(10, 0, 1, "task-guide-validation:third-win");
        Require(profile.GetMainlineTaskState(1000, out taskState).Status == ProgressionResultStatus.Ready && taskState == OfflineMainlineTaskState.Completed,
            "Original task 1000 is claimable before the guide points to its real button");
        Call(Read(runtime, "hud"), "UpdateWorldLabels"); yield return null;
        Require(Node(runtime, "TaskListItem.Itself") && Node(runtime, "TaskListItem.ClaimBtn")
            && !Node(runtime, "TaskListItem.TraceBtn"), "The source row registers itself and claim, while its hidden trace button unregisters");
        Require((bool)Call(runtime, "CanAutoStartStory", graphs["FirstGetTaskReward"]), "Source task and actual registered row jointly enable the guide");
        runtime.AutoStartPaused = false; Call(runtime, "EvaluateAutoStartStories"); runtime.AutoStartPaused = true;
        Require((string)Read(runtime, "activeStoryRootKey") == "FirstGetTaskReward", "The original automatic dispatcher selects the first-task guide");
        bool clicked = false; float deadline = Time.realtimeSinceStartup + 30;
        while ((int)Call(runtime, "GetStoryPlayCount", "FirstGetTaskReward") == 0)
        {
            Require(Time.realtimeSinceStartup < deadline && (bool)Read(runtime, "storyRunning"), "The task guide completes through the actual claim button");
            var target = Node(runtime, "TaskListItem.ClaimBtn");
            if (!clicked && target && Click(target.GetComponent<Button>()))
            {
                clicked = true; yield return Capture("map10-first-task-claimed.png");
            }
            yield return null;
        }
        Require(clicked && profile.GetMainlineTaskState(1000, out taskState).Status == ProgressionResultStatus.Ready
            && taskState == OfflineMainlineTaskState.Received, "Only the actual claim callback receives the task and records the guide completion");
        Debug.Log("MAP10_FIRST_TASK_REWARD_GUIDE_PASSED");

        // The authored guide starts at 75%, while task 1005 remains unfinished
        // until 100%. Keep actual remaining entities available for tracing.
        Require(profile.SetMapRegionProgress(10, 0, 7500).Status != ProgressionResultStatus.InvalidState,
            "Prepare only the original tracking threshold, leaving the successor task unfinished");
        Call(runtime, "RefreshEntityActivity"); Call(Read(runtime, "hud"), "UpdateWorldLabels"); yield return null;
        Require((bool)Call(runtime, "CanAutoStartStory", graphs["MapTrack"]), "The original region-progress and first-battle predicates enable tracking");
        runtime.AutoStartPaused = false; Call(runtime, "EvaluateAutoStartStories"); runtime.AutoStartPaused = true;
        Require((string)Read(runtime, "activeStoryRootKey") == "MapTrack", "The real dispatcher starts the source tracking guide");
        var ui = (OfficialWorldUiRenderer)Read(Read(runtime, "hud"), "ui");
        bool traced = false, sawText = false; deadline = Time.realtimeSinceStartup + 60;
        while ((int)Call(runtime, "GetStoryPlayCount", "MapTrack") == 0)
        {
            Require(Time.realtimeSinceStartup < deadline && (bool)Read(runtime, "storyRunning"), "The entire source tracking graph reaches its finish");
            if ((bool)Read(runtime, "dialogueWaiting") && !(bool)Read(runtime, "dialogueContentSwitchWaiting"))
            {
                var root = ui.NativeWindows.Find("Story/TalkDialog");
                if (root)
                {
                    var labels = root.GetComponentsInChildren<TMPro.TMP_Text>(true);
                    sawText |= labels.Any(label => label.gameObject.activeInHierarchy && label.textInfo.characterCount > 0 && label.name == "TalkText");
                    Click(root.transform.Find("NextBtn")?.GetComponent<Button>());
                }
            }
            else
            {
                var trace = Node(runtime, "TaskListItem.TraceBtn");
                if (!traced && trace && Click(trace.GetComponent<Button>()))
                { traced = true; yield return Capture("map10-task-tracking-guide.png"); }
            }
            yield return null;
        }
        Require(traced && sawText && runtime.DirectionTracking != null, "The source tracking dialogue and real trace button execute on the live native HUD");
        Require(!Node(runtime, "TaskListItem.TraceBtn"), "Starting tracking hides and unregisters the original trace button");
        experience = profile.Save.Player.Experience;
        profile.GetCurrentTask(out var after, out _); taskAfter = after?.classId ?? 0;
        Debug.Log("MAP10_TASK_TRACKING_GUIDE_PASSED");
    }
    static IEnumerator Capture(string file)
    {
        yield return new WaitForEndOfFrame();
        ScreenCapture.CaptureScreenshot(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), file));
        yield return new WaitForEndOfFrame();
    }
    public static void VerifyRestored(OfficialMainlineMapRuntime runtime)
    {
        var profile = (OfflineMainlineProgressSession)Read(runtime, "progressionSave");
        Require((int)Call(runtime, "GetStoryPlayCount", "FirstGetTaskReward") == 1
            && (int)Call(runtime, "GetStoryPlayCount", "MapTrack") == 1, "Cold reopen restores exactly one completion of both original task guides");
        Require(profile.GetMainlineTaskState(1000, out var state).Status == ProgressionResultStatus.Ready && state == OfflineMainlineTaskState.Received,
            "The actual first task remains received after reopening");
        profile.GetCurrentTask(out var task, out _);
        Require((task?.classId ?? 0) == taskAfter && profile.Save.Player.Experience == experience,
            "Cold reopen preserves the successor task and rewards without claiming twice");
        Debug.Log("MAP10_TASK_GUIDES_RESTORE_PASSED");
    }
}
