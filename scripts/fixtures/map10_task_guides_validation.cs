using System;
using System.Collections;
using System.IO;
using System.Linq;
using System.Reflection;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.Progression;
using Zjcs.Presentation.World;

public static class Map10TaskGuidesValidation
{
    const BindingFlags Flags = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic;
    static object Field(object owner, string name) => owner.GetType().GetField(name, Flags).GetValue(owner);
    static object Call(object owner, string name, params object[] args) => owner.GetType().GetMethod(name, Flags).Invoke(owner, args);
    static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); }
    static int Count(OfficialMainlineMapRuntime runtime, string key) => (int)Call(runtime, "GetStoryPlayCount", key);
    static Button Button(OfficialMainlineMapRuntime runtime, string key)
    {
        var registry = Field(runtime, "storyUiNodes");
        var node = (GameObject)registry.GetType().GetMethods().Single(method => method.Name == "GetNode" && !method.IsGenericMethod)
            .Invoke(registry, new object[] { key });
        Require(node && node.activeInHierarchy, "The original task button is registered and visible: " + key);
        var button = node.GetComponent<Button>();
        Require(button && button.isActiveAndEnabled && button.interactable, "The original task button accepts input: " + key);
        return button;
    }
    static GameObject Task(OfficialMainlineMapRuntime runtime) => (GameObject)Field(Field(runtime, "hud"), "pinnedWorldTask");
    static string TaskText(OfficialMainlineMapRuntime runtime) => System.Text.RegularExpressions.Regex.Replace(
        string.Join(" ", Task(runtime).GetComponentsInChildren<TMP_Text>(false).Select(text => text.text)), "<[^>]*>", "");
    static void Refresh(OfficialMainlineMapRuntime runtime) => Call(Field(runtime, "hud"), "UpdateWorldLabels");
    static void Screenshot(string name) => ScreenCapture.CaptureScreenshot(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), name + ".png"));

    public static IEnumerator Check(OfficialMainlineMapRuntime runtime)
    {
        var drag = StoryCameraDragRuntimeValidation.Check(runtime);
        while (drag.MoveNext()) yield return drag.Current;
        var save = (OfflineMainlineProgressSession)Field(runtime, "progressionSave");
        save.GetCurrentTask(out var initialTask, out _);
        Require(initialTask.classId == 1000, "The original first task is still active before the claim guide");
        var condition = initialTask.finishCondition;
        save.GetTaskProgress(condition, out long current, out long target);
        Refresh(runtime);
        Require(TaskText(runtime).Contains(current + "/" + target),
            "The current native row displays the actual saved battle count: " + TaskText(runtime));
        Debug.Log("MAP10_TASK_ACTUAL_BATTLE_COUNT " + current + "/" + target);

        // Explicit isolated profile preconditions for the task UI/trigger test.
        // These receipts do not stand for successful battle playthroughs.
        for (long index = current; index < target; index++)
            Require(save.RecordMapBattle(condition.mapClassId, condition.region, condition.result,
                "map10-task-guide-fixture-win-" + index).IsApplied,
                "Prepare the isolated task condition with declared fixture receipts");
        Refresh(runtime);
        Require(TaskText(runtime).Contains("2/2"), "The completed battle-count description preserves numerator and target");
        Require(Count(runtime, "FirstGetTaskReward") == 0, "Claim guide begins uncompleted");
        runtime.AutoStartPaused = false;
        Call(runtime, "EvaluateAutoStartStories");
        float deadline = Time.realtimeSinceStartup + 20;
        while ((string)Field(runtime, "activeStoryRootKey") != "FirstGetTaskReward")
        {
            Require(Time.realtimeSinceStartup < deadline, "The real automatic condition evaluator accepts the prepared task and registered row for FirstGetTaskReward");
            yield return null;
        }
        for (int frame = 0; frame < 20; frame++) yield return null;
        Require(Count(runtime, "FirstGetTaskReward") == 0 && !save.Save.Tasks.ClaimedMainlineTaskIds.Contains(1000),
            "The authored claim guide waits for actual button input");
        Screenshot("map10-task-claim-guide"); yield return new WaitForEndOfFrame();
        // Isolate this graph's finish from later, separately migrated triggers.
        runtime.AutoStartPaused = true;
        Button(runtime, "TaskListItem.ClaimBtn").onClick.Invoke();
        deadline = Time.realtimeSinceStartup + 10;
        while (Count(runtime, "FirstGetTaskReward") == 0)
        {
            Require(Time.realtimeSinceStartup < deadline, "The native claim button advances the original guide through FinishStory");
            yield return null;
        }
        runtime.AutoStartPaused = true;
        Require(Count(runtime, "FirstGetTaskReward") == 1 && save.Save.Tasks.ClaimedMainlineTaskIds.Contains(1000),
            "The real task transaction and one original guide completion are both persisted");

        Require(save.SetMapRegionProgress(10, 0, 7500).IsApplied, "Prepare the declared isolated 75-percent progress precondition for MapTrack");
        Refresh(runtime);
        Require(TaskText(runtime).Contains("75/100"), "The native task row displays the original region progress bar: " + TaskText(runtime));
        var reader = new Zjcs.Offline.HomeTaskUI.OfflineHomeTaskConditionReader(save,
            Zjcs.Offline.HomeHudUI.OfflineHomeMainlineTaskData.LoadDefault(), null, null);
        var homeDescription = reader.Finish(1005).GetDescComponent(new Zjcs.Official.HomeTaskUI.ICondition.DataHub(), null, null, null);
        Require((string)homeDescription.Args[1] == "75%" && (string)homeDescription.Args[2] == "100%",
            "The shared Home condition reader preserves the original percentage description arguments");
        Button(runtime, "TaskListItem.TraceBtn");
        runtime.AutoStartPaused = false;
        Call(runtime, "EvaluateAutoStartStories");
        deadline = Time.realtimeSinceStartup + 20;
        while ((string)Field(runtime, "activeStoryRootKey") != "MapTrack")
        {
            Require(Time.realtimeSinceStartup < deadline, "The original map/region/progress/registration conditions automatically trigger MapTrack");
            yield return null;
        }
        deadline = Time.realtimeSinceStartup + 20;
        while (!(bool)Field(runtime, "dialogueWaiting"))
        {
            Require(Time.realtimeSinceStartup < deadline, "The original MapTrack graph opens its authored dialogue");
            yield return null;
        }
        do
        {
            Require(Time.realtimeSinceStartup < deadline, "The authored MapTrack dialogue reaches its native trace-button guide");
            if ((bool)Field(runtime, "dialogueWaiting"))
            {
                var root = GameObject.Find("OfficialMap10UI");
                var next = root.GetComponentsInChildren<Button>(false).SingleOrDefault(button => button.name == "NextBtn");
                if (next) next.onClick.Invoke();
            }
            yield return null;
        } while ((bool)Field(runtime, "dialogueWaiting") || (bool)Field(runtime, "dialogueContentSwitchWaiting"));
        for (int frame = 0; frame < 30; frame++) yield return null;
        Require(Count(runtime, "MapTrack") == 0, "The original tracking guide remains pending without a trace click");
        Screenshot("map10-task-trace-guide"); yield return new WaitForEndOfFrame();
        runtime.AutoStartPaused = true;
        Button(runtime, "TaskListItem.TraceBtn").onClick.Invoke();
        deadline = Time.realtimeSinceStartup + 10;
        while (Count(runtime, "MapTrack") == 0)
        {
            Require(Time.realtimeSinceStartup < deadline, "The real trace button completes MapTrack");
            yield return null;
        }
        runtime.AutoStartPaused = true;
        var tracking = Field(runtime, "tracking");
        Require(Count(runtime, "MapTrack") == 1 && (bool)tracking.GetType().GetProperty("IsTaskTracked").GetValue(tracking),
            "One authored completion accompanies the actual shared map task tracker");
        Debug.Log("MAP10_TASK_GUIDES_RUNTIME_PASSED");
    }

    public static void VerifyRestored(OfficialMainlineMapRuntime runtime)
    {
        foreach (string key in new[] { "FirstGetTaskReward", "MapTrack" })
            Require(Count(runtime, key) == 1 && (bool)Call(runtime, "HasStory", key), "Cold reload restores exactly one completed task guide: " + key);
        Require(((OfflineMainlineProgressSession)Field(runtime, "progressionSave")).Save.Tasks.ClaimedMainlineTaskIds.Contains(1000),
            "Cold reload preserves the real task claim");
        StoryCameraDragRuntimeValidation.VerifyRestored(runtime);
        var graphs = (IDictionary)Field(runtime, "stories");
        foreach (string key in new[] { "FirstBattle", "DragCameraGuide", "FirstGetTaskReward", "MapTrack" })
            Require(!(bool)Call(runtime, "CanAutoStartStory", graphs[key]), "The original completed story condition rejects replay after cold reload: " + key);
        Debug.Log("MAP10_TASK_GUIDES_RESTORE_PASSED");
    }
}
