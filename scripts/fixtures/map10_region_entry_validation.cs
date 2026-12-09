using System;
using System.Collections;
using System.IO;
using System.Linq;
using System.Reflection;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Offline.World;
using Zjcs.Presentation.World;

public static class Map10RegionEntryValidation
{
    const BindingFlags Flags = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic;
    public static void Check(OfficialMainlineMapRuntime runtime)
    {
        var type = runtime.GetType();
        var navigation = type.GetField("navigation", Flags).GetValue(runtime);
        var grid = navigation.GetType().GetField("currentGrid", Flags);
        var previous = type.GetField("storyRegionPreviousGrid", Flags);
        var moved = type.GetField("storyRegionIsMove", Flags);
        var initialize = type.GetMethod("InitializeStoryRegionEntry", Flags);
        var update = type.GetMethod("RecordStoryRegionPosition", Flags);
        var evaluate = type.GetMethod("EvaluateStoryBoolean", Flags);
        var source = JObject.Parse(Resources.Load<TextAsset>("StoryCameraValidation/island-stories").text);
        var originalGrid = grid.GetValue(navigation);
        var originalPrevious = previous.GetValue(runtime);
        var originalMoved = moved.GetValue(runtime);
        var session = (OfficialWorldMapSession)type.GetField("session", Flags).GetValue(runtime);
        var nav = session.Definition.Navigation;
        var samples = Enumerable.Range(0, 5).Select(region =>
            (from y in Enumerable.Range(0, nav.Height)
             from x in Enumerable.Range(0, nav.Width)
             let point = new MapGridPoint(x, y)
             where runtime.CommonModules.RegionMap.RegionAt(point) == region
             select point).Take(2).ToArray()).ToArray();
        Require(samples.All(points => points.Length == 2), "Every island region supplies two real navigation cells.");
        try
        {
            foreach (string key in new[] { "PromotedZB", "UnlockMonument" })
            {
                // Exercise independently authenticated current nodes even while
                // another story's full runtime projection is still being ported.
                var raw = ((JObject)source["graphs"][key]["nodes"]).Properties()
                    .Select(p => p.Value).Single(node => (string)node["_type"] == "EnterMapRegionConditionNode");
                var authored = new Map10RuntimeStoryNode { id = (int)raw["NodeId"],
                    type = (string)raw["_type"], sourceJson = raw.ToString() };
                var story = new Map10RuntimeStory { key = key, nodes = new[] { authored } };
                bool Check(int target, int onlyMove, int status = 0, int map = 10)
                {
                    var fields = JObject.Parse(authored.sourceJson);
                    fields["RegionId"] = target; fields["OnlyCheckMove"] = onlyMove;
                    fields["RegionStatus"] = status; fields["MapClassId"] = map;
                    var node = new Map10RuntimeStoryNode { type = authored.type, sourceJson = fields.ToString() };
                    return (bool)evaluate.Invoke(runtime, new object[] { story, node, 0 });
                }
                void SetInitial(int region)
                { grid.SetValue(navigation, samples[region][0]); initialize.Invoke(runtime, null); }
                void Move(MapGridPoint next)
                {
                    var before = (MapGridPoint)grid.GetValue(navigation);
                    update.Invoke(runtime, new object[] { before, next }); grid.SetValue(navigation, next);
                }
                foreach (int region in Enumerable.Range(0, 5))
                {
                    SetInitial(region);
                    Require(Check(region, 0) && !Check(region, 1), "Initial registration differs from movement: " + key);
                    Require(!Check(region, 0, map: 11), "Another map cannot meet the island condition.");
                    int status = runtime.CommonModules.RegionMap.ReadRegions().Single(r => r.Region == region).IsPublic ? 2 : 1;
                    Require(Check(region, 0, status) && !Check(region, 0, 3 - status), "Region status uses the actual shared region.");
                    Move(samples[region][1]);
                    Require(!Check(region, 0) && !Check(region, 1), "Moving within a region is not entering it.");
                    Require(Check(-1, 1, 3 - status), "Original wildcard exits before movement and status checks.");
                    int nextRegion = (region + 1) % 5;
                    Move(samples[nextRegion][0]);
                    Require(Check(nextRegion, 0) && Check(nextRegion, 1) && !Check(region, 0), "Crossing regions meets only the entered target.");
                    initialize.Invoke(runtime, null);
                    Require(Check(nextRegion, 0) && !Check(nextRegion, 1), "Scene registration resets movement state.");
                    previous.SetValue(runtime, null);
                    Require(!Check(-1, 0), "No previous position cannot satisfy even a wildcard.");
                }
            }
            grid.SetValue(navigation, originalGrid);
            previous.SetValue(runtime, originalPrevious); moved.SetValue(runtime, originalMoved);
            var path = type.GetField("mapSavePath", Flags);
            var originalPath = path.GetValue(runtime);
            try
            {
                // A regular owned marker file cannot be used as a parent directory.
                // The actual map transaction must recover both grid and predicate state.
                path.SetValue(runtime, Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),
                    ".zjcs-validation.json", "blocked-save.json"));
                var puzzles = type.GetField("puzzleModule", Flags).GetValue(runtime);
                bool saved = (bool)puzzles.GetType().GetMethod("SavePuzzleMutation", Flags).Invoke(puzzles,
                    new object[] { (Action)(() => {
                        update.Invoke(runtime, new object[] { (MapGridPoint)originalGrid, samples[4][0] });
                        grid.SetValue(navigation, samples[4][0]);
                    }) });
                Require(!saved && grid.GetValue(navigation).Equals(originalGrid)
                    && Equals(previous.GetValue(runtime), originalPrevious)
                    && Equals(moved.GetValue(runtime), originalMoved), "Failed map save restores the entry condition with the player position.");
            }
            finally { path.SetValue(runtime, originalPath); }
            Debug.Log("MAP10_REGION_ENTRY_CONDITIONS_PASSED stories=2 regions=5 rollback=true");
        }
        finally
        { grid.SetValue(navigation, originalGrid); previous.SetValue(runtime, originalPrevious); moved.SetValue(runtime, originalMoved); }
    }
    static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); }
}
