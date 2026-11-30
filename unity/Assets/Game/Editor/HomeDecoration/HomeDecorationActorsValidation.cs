using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Presentation.Home;

public static class HomeDecorationActorsValidation
{
    static int checks;
    static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidDataException(message);
        checks++;
    }
    public static void Run()
    {
        try {
            string project = Environment.GetEnvironmentVariable("ZJCS_DECORATION_PROJECT");
            Require(!string.IsNullOrEmpty(project) && Path.GetFullPath(Application.dataPath).Equals(
                Path.Combine(Path.GetFullPath(project), "Assets"), StringComparison.OrdinalIgnoreCase),
                "Use the owning independent validation project");
            var source = HomeForcedStoryActionPlayer.LoadSource("Home/Decoration/actor-actions");
            var combined = HomeForcedStoryActionPlayer.LoadSources("Home/forced-story-actions", "Home/Decoration/actor-actions");
            Require(JToken.DeepEquals(combined["behaviours"]["Player"]["PlayerReset"], source["behaviours"]["Player"]["PlayerReset"])
                && JToken.DeepEquals(combined["behaviours"]["Pet"], source["behaviours"]["Pet"]), "One actor catalog retains the original decoration records");
            var original = HomeForcedStoryActionPlayer.LoadSource();
            Require(((JObject)original["graphs"]).Properties().All(row => JToken.DeepEquals(combined["graphs"][row.Name], row.Value))
                && JToken.DeepEquals(combined["behaviours"]["Npc"], original["behaviours"]["Npc"]), "Existing story graphs and NPC records survive catalog composition");
            Require(JToken.DeepEquals(combined, HomeForcedStoryActionPlayer.LoadSources("Home/forced-story-actions", "Home/Decoration/actor-actions", "Home/Decoration/actor-actions")),
                "Repeated identical source registration preserves record identity values");
            var sharedEvents = new List<JObject>(); var shared = new HomeForcedStoryActionPlayer(combined, sharedEvents.Add);
            shared.Force("Player", "StoryStun"); shared.Force("Player", "PlayerReset"); shared.ForceFinish("StoryStun"); shared.Tick(0);
            Require(shared.IsRunning && shared.Failure == null, "Switching to decoration uses one running actor action and rejects a stale finishing request");
            shared.ForceFinish("PlayerReset"); shared.Tick(0);
            Require(!shared.IsRunning, "The shared player can finish its selected decoration action");
            Require(((JObject)source["anchors"]).Properties().Select(row => row.Name).OrderBy(value => value)
                .SequenceEqual(new[] { "pet_reset_point", "player_reset_point" }), "Both original ground anchors are retained");
            var events = new List<JObject>();
            var player = new HomeForcedStoryActionPlayer(source, events.Add);
            player.Force("Player", "PlayerReset");
            Require(events.Select(value => (string)value["_type"]).SequenceEqual(new[] {
                "ActionSnapToAnchorNode", "ActionPlayOverrideClipNode", "ActionSetDirectionNode" }), "Original player reset action order");
            Require((string)events[0]["AnchorId"] == "player_reset_point" && (string)events[1]["_clipName"] == "home/idle_01"
                && (int)events[2]["Direction"] == 1, "Original player anchor, override clip and direction");
            player.Tick(1);
            Require(player.IsRunning && events.Count == 3, "The authored planned duration holds the reset pose without replaying commands");
            player.ForceFinish("EditHomeSkin"); player.Tick(0);
            Require(player.IsRunning, "Finishing another behaviour cannot end the current action");
            player.ForceFinish("PlayerReset");
            Require(player.IsRunning, "Force finish waits for the next graph tick");
            player.Tick(0);
            Require(!player.IsRunning && events.Count == 3, "The original sustain wait consumes force finish without replay");
            player.Force("Player", "PlayerReset"); player.Tick(0);
            Require(player.IsRunning && events.Count == 6, "A new forced action clears the previous finishing flag");
            events.Clear(); player.Force("Pet", "EditHomeSkin");
            Require(events.Select(value => (string)value["_type"]).SequenceEqual(new[] {
                "ActionSnapToAnchorNode", "ActionPlayAnimationNode", "ActionApplyRenderPresetNode" }), "Original pet edit action order");
            Require((string)events[0]["AnchorId"] == "pet_reset_point" && (string)events[1]["Trigger"] == "idle"
                && (string)events[2]["PresetId"] == "pet_outside_default", "Original pet anchor, animation trigger and render preset");
            player.ForceFinish("EditHomeSkin"); player.Tick(0);
            Require(!player.IsRunning, "Pet planned wait finishes through the same original branch");
            var zero = (JObject)source.DeepClone();
            zero["behaviours"]["Player"]["PlayerReset"]["definition"]["DefaultDurationRange"] = JObject.Parse("{x:0,y:0}");
            var zeroPlayer = new HomeForcedStoryActionPlayer(zero, _ => {});
            zeroPlayer.Force("Player", "PlayerReset");
            Require(zeroPlayer.IsRunning, "A zero planned duration still enters Running on its first tick");
            zeroPlayer.Tick(0); Require(!zeroPlayer.IsRunning, "The zero planned wait completes on its next tick");
            var storyEvents = new List<JObject>();
            var story = new HomeForcedStoryActionPlayer(HomeForcedStoryActionPlayer.LoadSource(), storyEvents.Add);
            story.Force("Npc", "PortalLeave"); story.ForceFinish("PortalLeave"); story.Tick(.1f);
            Require(story.IsRunning && storyEvents.Count == 1, "Force finish does not skip the original fixed-duration wait");
            story.Tick(.11f); Require(!story.IsRunning && storyEvents.Count == 2, "Fixed wait preserves its original timing");
            var sustain = new HomeForcedStoryActionPlayer(HomeForcedStoryActionPlayer.LoadSource(), _ => {},
                () => throw new Exception("Force finishing must skip the timed selector"));
            sustain.Force("Player", "StoryStun"); sustain.ForceFinish("StoryStun"); sustain.Tick(0);
            Require(!sustain.IsRunning, "The existing keep wait uses the same original force finishing rule");
            Debug.Log("HOME_DECORATION_ACTORS_CHECKS=" + checks);
            Debug.Log("HOME_DECORATION_ACTORS_PASSED");
            EditorApplication.Exit(0);
        } catch (Exception error) {
            Debug.LogException(error);
            EditorApplication.Exit(1);
        }
    }
}
