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
        string wardrobe = JsonUtility.ToJson(home.Profile.Save.Player.Wardrobe);
        int storyCount = home.Profile.StoryCount("FirstBattle"), storyStatus = home.Profile.StoryStatus("FirstBattle");
        var limit = Field<Zjcs.Official.HomeEnvironmentTime.IHomeNaturalTimeLimit>(home, "naturalTimeLimit");
        Require(limit.IsLimited && !player.GraphHost.NeedWearSleepCloth(),
            "Unfinished FirstBattle below Level 10 retains the original natural-time sleep restriction");
        Require(home.Profile.SetStoryProgress("FirstBattle", 1, 2, "bed-test:sleep-time-unlock").IsApplied,
            "Prepare the official Function 90 story prerequisite in the isolated save");
        yield return WaitFrames(6);
        Require(!limit.IsLimited, "Committed FirstBattle completion unlocks actual Home natural time");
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
        player.PlayStoryBehaviour("Sleep");
        deadline = Time.realtimeSinceStartup + 120;
        while ((!quilt.StateSwitcher.State || !animator.GetCurrentAnimatorClipInfo(0)
            .Any(value => value.clip.name.StartsWith("home/sleep_", StringComparison.Ordinal)))
            && Time.realtimeSinceStartup < deadline) yield return null;
        Require(quilt.StateSwitcher.State && animator.GetCurrentAnimatorClipInfo(0)
            .Any(value => value.clip.name.StartsWith("home/sleep_", StringComparison.Ordinal)),
            "Original sleep graph reaches the active bed, starts its sleep clip and raises Quilt");
        CheckQuiltObjects(quilt, true);
        yield return WaitFrames(180);
        FocusBed(home);
        yield return Capture("04b-bed-native-sleep.png");

        player.FinishForcedBehaviour("Sleep");
        deadline = Time.realtimeSinceStartup + 30;
        while (quilt.StateSwitcher.State && Time.realtimeSinceStartup < deadline) yield return null;
        Require(!quilt.StateSwitcher.State, "Normal graph exit clears the active native bed quilt");
        CheckQuiltObjects(quilt, false);
        seconds = environment.HomeDateTime.GetHomeDayTime().GetSecondsSinceStartOfDay(config);
        environment.HomeDateTime.Update(config.SecondsPerDay + 12 * 3600 - seconds);
        deadline = Time.realtimeSinceStartup + 120;
        while (player.IsWearingSleepCloth() && Time.realtimeSinceStartup < deadline) yield return null;
        Require(!player.IsWearingSleepCloth(), "Natural daytime decision restores the player's appearance");
        home.Profile.Reload();
        Require(JsonUtility.ToJson(home.Profile.Save.Player.Wardrobe) == wardrobe,
            "Active-room sleep and waking preserve the cold-read saved wardrobe");
        FocusBed(home);
        yield return Capture("04c-bed-native-awake.png");
        Require(home.Profile.SetStoryProgress("FirstBattle", storyCount, storyStatus,
            "bed-test:sleep-time-restore").IsApplied, "Restore the isolated story prerequisite after sleep verification");
        yield return WaitFrames(3);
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
            Require(selected.Length > 0 && selected.All(value => value && value.activeInHierarchy),
                "Selected native quilt meshes are active: " + state);
            Require(rows.SelectMany(row => row.GameObjects).Where(value => !selected.Contains(value))
                .All(value => value && !value.activeSelf), "Other native quilt meshes are hidden: " + state);
        }
    }
}
