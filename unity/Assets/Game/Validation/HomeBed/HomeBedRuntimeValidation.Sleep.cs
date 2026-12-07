using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Official.HomeFurniture;
using Zjcs.Official.HomeUI;
using Zjcs.Official.WorldUI;
using Zjcs.Presentation.Home;

public static partial class HomeBedRuntimeValidation
{
    private static IEnumerator CheckNativeSleep()
    {
        var player = Field<HomePlayerActorView>(home, "homePlayer");
        Require(player.GraphHost != null, "Full native Home owns the original player graph");
        home.Profile.Reload();
        string wardrobe = JsonUtility.ToJson(home.Profile.Save.Player.Wardrobe);
        int storyCount = home.Profile.StoryCount("FirstBattle"), storyStatus = home.Profile.StoryStatus("FirstBattle");
        var limit = Field<Zjcs.Official.HomeEnvironmentTime.IHomeNaturalTimeLimit>(home, "naturalTimeLimit");
        Require(limit.IsLimited && !player.GraphHost.NeedWearSleepCloth(),
            "Unfinished FirstBattle below Level 10 retains the original natural-time sleep restriction");
        Require(home.Profile.SetStoryProgress("FirstBattle", 1, 2, "bed-test:sleep-time-unlock").IsApplied,
            "Prepare the official Function 90 story prerequisite in the isolated save");
        yield return WaitFrames(6);
        Require(!limit.IsLimited, "Committed FirstBattle completion unlocks actual Home natural time");
        yield return CheckNativeSleepInCurrentRoom("04b-bed-native-sleep.png", "04c-bed-native-awake.png", wardrobe);
        Require(home.Profile.SetStoryProgress("FirstBattle", storyCount, storyStatus,
            "bed-test:sleep-time-restore").IsApplied, "Restore the isolated story prerequisite after sleep verification");
        yield return WaitFrames(3);
    }

    private static IEnumerator CheckNativeSleepInCurrentRoom(string sleepFrame, string awakeFrame, string wardrobe = null)
    {
        var player = Field<HomePlayerActorView>(home, "homePlayer");
        Require(player.GraphHost != null, "Current native room owns the original player graph: " + sleepFrame);
        Require(!Field<Zjcs.Official.HomeEnvironmentTime.IHomeNaturalTimeLimit>(home, "naturalTimeLimit").IsLimited,
            "Natural time is unlocked for the selected native bed and room: " + sleepFrame);
        if (wardrobe == null) {
            // Read stored values before taking the persistence baseline.
            home.Profile.Reload();
            wardrobe = JsonUtility.ToJson(home.Profile.Save.Player.Wardrobe);
        }
        var environment = home.Environment;
        var config = ((Zjcs.Official.HomeEnvironmentTime.IHomeEnvironmentManager)environment).Config.Value;
        float seconds = environment.HomeDateTime.GetHomeDayTime().GetSecondsSinceStartOfDay(config);
        environment.HomeDateTime.Update((seconds > 23 * 3600 ? config.SecondsPerDay : 0) + 23 * 3600 - seconds);
        yield return WaitFrames(3);
        Require(player.GraphHost.NeedWearSleepCloth(), "Owned native bed permits nighttime sleep clothes");
        float deadline = Time.realtimeSinceStartup + 120;
        while (!player.IsWearingSleepCloth() && Time.realtimeSinceStartup < deadline) yield return null;
        Require(player.IsWearingSleepCloth(), "Natural decision changes into sleep clothes in the active native room");

        var quilt = home.NativeFurnitureInstance(EFurniture.Bed)
            .GetComponentsInChildren<HomeSwitcherActionEventHandler>(true).Single(value => value.EventName == "Quilt");
        var animator = player.GameObject.GetComponent<Animator>();
        Require(player.GraphHost.ForceBehaviour("Sleep", Zjcs.Official.HomeActorGraphs.HomeForceSwitchMode.FinishCurrentAction),
            "Queue sleep after the current original action completes its normal exit");
        deadline = Time.realtimeSinceStartup + 120;
        string lastState = null;
        int remainingStates = 24;
        while ((!quilt.StateSwitcher.State || !animator.GetCurrentAnimatorClipInfo(0)
            .Any(value => value.clip.name.StartsWith("home/sleep_", StringComparison.Ordinal)))
            && Time.realtimeSinceStartup < deadline) {
            string state = DescribeSleepState(player, quilt, animator);
            if (remainingStates > 0 && state != lastState) {
                Debug.Log("HOME_SLEEP_STATE " + sleepFrame + " position=" + player.Transform.position + " " + state);
                lastState = state;
                remainingStates--;
            }
            yield return null;
        }
        Debug.Log("HOME_SLEEP_FINAL " + sleepFrame + " " + DescribeSleepState(player, quilt, animator));
        Require(quilt.StateSwitcher.State && animator.GetCurrentAnimatorClipInfo(0)
            .Any(value => value.clip.name.StartsWith("home/sleep_", StringComparison.Ordinal)),
            "Original sleep graph reaches the active bed, starts its sleep clip and raises Quilt");
        CheckQuiltObjects(quilt, true);
        yield return WaitFrames(180);
        FocusBed(home);
        yield return Capture(sleepFrame);

        player.FinishForcedBehaviour("Sleep");
        deadline = Time.realtimeSinceStartup + 30;
        while (quilt.StateSwitcher.State && Time.realtimeSinceStartup < deadline) yield return null;
        Require(!quilt.StateSwitcher.State, "Normal graph exit clears the active native bed quilt");
        CheckQuiltObjects(quilt, false);
        seconds = environment.HomeDateTime.GetHomeDayTime().GetSecondsSinceStartOfDay(config);
        environment.HomeDateTime.Update(config.SecondsPerDay + 12 * 3600 - seconds);
        deadline = Time.realtimeSinceStartup + 120;
        while ((player.IsWearingSleepCloth() || player.GraphHost.Blackboard.SelectedBehaviourId == "ChangeSleepCloth")
            && Time.realtimeSinceStartup < deadline) yield return null;
        Require(!player.IsWearingSleepCloth() && player.GraphHost.Blackboard.SelectedBehaviourId != "ChangeSleepCloth",
            "Natural daytime clothing action completes before showing the restored player appearance");
        home.Profile.Reload();
        if (JsonUtility.ToJson(home.Profile.Save.Player.Wardrobe) != wardrobe)
            Debug.Log("HOME_SLEEP_WARDROBE " + sleepFrame + " before=" + wardrobe + " after="
                + JsonUtility.ToJson(home.Profile.Save.Player.Wardrobe));
        Require(JsonUtility.ToJson(home.Profile.Save.Player.Wardrobe) == wardrobe,
            "Active-room sleep and waking preserve the cold-read saved wardrobe");
        FocusBed(home);
        yield return Capture(awakeFrame);
    }

    private static string DescribeSleepState(HomePlayerActorView player, HomeSwitcherActionEventHandler quilt, Animator animator)
    {
        var host = player.GraphHost;
        var state = new Dictionary<string, object> {
            ["phase"] = host.Phase.ToString(), ["quilt"] = quilt.StateSwitcher.State,
            ["clips"] = animator.GetCurrentAnimatorClipInfo(0).Select(value => value.clip.name).ToArray()
        };
        foreach (var field in host.Blackboard.GetType().GetFields(System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.Public))
            if (field.FieldType.IsPrimitive || field.FieldType.IsEnum || field.FieldType == typeof(string))
                state[field.Name] = field.GetValue(host.Blackboard)?.ToString();
        var orchestrator = Field<object>(host, "orchestrator");
        var graph = Field<UnityEngine.Object>(orchestrator, "mCurrentActionGraph");
        state["graph"] = graph ? graph.name : null;
        var running = new List<int>();
        Prop<Zjcs.Official.HomeActorGraphs.HomeGraphNodeRuntimeStateStore>(orchestrator, "ActionRuntimeStateStore").FillRunningNodeIds(running);
        state["runningNodes"] = running;
        return Newtonsoft.Json.JsonConvert.SerializeObject(state);
    }

    private static void CheckQuiltObjects(HomeSwitcherActionEventHandler quilt, bool state)
    {
        var configs = Field<List<IWorldStateConfig>>(quilt.StateSwitcher, "mStateConfigs")
            .OfType<WorldStateGameObjectConfig>().ToArray();
        Require(configs.Length > 0, "Quilt uses the original serialized native object bindings");
        foreach (var config in configs)
        {
            var rows = Field<WorldStateGameObjectData>(config, "mStateGameObjectData").GoConfig;
            var selected = rows.Where(row => (int)row.State == (state ? 1 : 0))
                .SelectMany(row => row.GameObjects).ToArray();
            // Some native skins bind only the sleeping quilt; waking hides it entirely.
            Require((!state || selected.Length > 0) && selected.All(value => value && value.activeInHierarchy),
                "Selected native quilt meshes are active: " + state);
            Require(rows.SelectMany(row => row.GameObjects).Where(value => !selected.Contains(value))
                .All(value => value && !value.activeSelf), "Other native quilt meshes are hidden: " + state);
        }
    }
}
