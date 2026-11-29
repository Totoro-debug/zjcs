using System;
using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEditor;
using Zjcs.Presentation.Home;

public static class HomeForcedStoryActionsValidation
{
    public static void Run()
    {
        try
        {
            JObject source = HomeForcedStoryActionPlayer.LoadSource();
            var events = new List<JObject>();
            var player = new HomeForcedStoryActionPlayer(source, events.Add);
            player.Force("Player", "StoryStun");
            Require(events.Select(value => (string)value["_type"]).SequenceEqual(new[] {
                "ActionSnapToAnchorNode", "ActionApplyRenderPresetNode", "ActionPlayOverrideClipNode" }), "Source player action order");
            Require((string)events[2]["_clipName"] == "home/wakeUp_02", "Stun uses the original prone motion");
            Require((string)events[0]["AnchorId"] == "player_wake_point", "Player uses the original ground binding");
            Require((int)source["sortingLayers"]["Mansion_Front01"] == 14, "Original player layer mapping");
            player.Tick(1f);
            Require(player.IsRunning && events.Count == 3, "Original sustain wait holds without replaying the preceding actions");
            player.Force("Player", "StoryWakeUp");
            Require(events.Count == 6 && (string)events[5]["_clipName"] == "home/wakeUp_01", "Next forced behaviour interrupts the sustained action");
            events.Clear();
            player.Force("Npc", "PortalLeave");
            Require(events.Count == 1 && (string)events[0]["_type"] == "ActionPlayableNode", "Portal playable starts before the original wait");
            player.Tick(.1f);
            Require(events.Count == 1 && player.IsRunning, "Portal does not snap before the original wait expires");
            player.Tick(.11f);
            Require(events.Count == 2 && (string)events[1]["_type"] == "ActionSnapToWorldPositionNode" && !player.IsRunning,
                "Portal snaps after source duration, with Home runtime time scaling");
            JObject modified = (JObject)source.DeepClone();
            modified["behaviours"]["Player"]["StoryStun"]["definition"]["DefaultDurationRange"] = JObject.Parse("{x:0,y:0}");
            string guid = (string)modified["behaviours"]["Player"]["StoryStun"]["graphGuid"];
            JObject wait = ((JObject)modified["graphs"][guid]["nodes"]).Properties().Select(value => (JObject)value.Value)
                .Single(value => (string)value["_type"] == "ActionWaitAndKeepNode");
            wait["ExitWhenPreviewFailed"] = 0;
            var scheduled = new HomeForcedStoryActionPlayer(modified, _ => {},
                () => new HomeForcedStoryActionPlayer.TimedSelection { BehaviourId = "StoryWakeUp", Duration = 10 });
            scheduled.Force("Player", "StoryStun");
            Require(scheduled.IsRunning, "Wait enters Running on its first tick");
            scheduled.Tick(0);
            Require(!scheduled.IsRunning, "A different timed selection exits even when preview failure would keep waiting");
            int attempts = 0;
            var failing = new HomeForcedStoryActionPlayer(source, command =>
            {
                attempts++;
                if ((string)command["_type"] == "ActionPlayOverrideClipNode")
                    throw new InvalidOperationException("Deliberately unavailable native motion");
            });
            bool rejected = false;
            try { failing.Force("Player", "StoryStun"); }
            catch (InvalidOperationException) { rejected = true; }
            Require(rejected && failing.Failure != null && !failing.IsRunning, "A failed native action stops its graph");
            failing.Tick(1);
            Require(attempts == 3, "A missing native motion is not retried on every Home frame");
            UnityEngine.Debug.Log("HOME_FORCED_STORY_ACTIONS_PASSED: original prone/wake sequence, interruption, portal timing and timed-selection exit.");
            EditorApplication.Exit(0);
        }
        catch (Exception error) { UnityEngine.Debug.LogException(error); EditorApplication.Exit(1); }
    }

    private static void Require(bool value, string message)
    { if (!value) throw new InvalidOperationException(message); }
}
