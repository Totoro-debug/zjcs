using System;
using System.Collections;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Presentation.World;

public static class Map10RegionCatalogValidation
{
    public static void Check(OfficialMainlineMapRuntime runtime)
    {
        var common = runtime.CommonModules;
        Require(common.IsReady, "Shared island modules must be mounted before checking regions.");
        var source = JObject.Parse(Resources.Load<TextAsset>("StoryCameraValidation/map10-entity-rules").text);
        var regions = common.RegionMap.ReadRegions();
        Require(regions.Count == 5 && regions.Select(r => r.Region).SequenceEqual(Enumerable.Range(0, 5)),
            "The island must expose each of its five regions.");
        var expectedAreas = new[] { new[] { 0 }, new[] { 1 }, new[] { 2 }, new[] { 3 }, new[] { 4, 5 } };
        var definition = ((OfficialWorldMapSession)OfficialMainlineMapInspection.Get(runtime, "session")).Definition;
        var configs = definition.Configs.Where(c => c.TableName == "TbMapRegionInfo")
            .Select(c => JObject.Parse(c.Json)).ToDictionary(c => (int)c["Region"]);
        foreach (var region in regions)
        {
            int id = region.Region;
            Require(region.Areas.SequenceEqual(expectedAreas[id]), "Region area ownership differs: " + id);
            var level = common.RegionLevels.ReadLevel(id);
            Require(level.Level == (int)configs[id]["Level"] && level.SubRank == (int)configs[id]["SubRank"],
                "Region level/subrank must come from its official row: " + id);
            var access = common.RegionUnlocks.ReadUnlock(id);
            Require(access.AccessibleConditionId == (int)configs[id]["AccessibleConditionId"]
                && access.LimitLevel == (int)configs[id]["LimitLevel"], "Region access binding differs: " + id);
        }
        Require(common.Statues.ReadEntities().Count == 0 && common.Mechanisms.ReadEntities().Count == 0
            && common.Ores.ReadEntities().Count == 0, "Island placements must not acquire invented statue, mechanism or ore nodes.");
        var plants = common.Gatherables.ReadEntities();
        var placed = (JArray)source["placement"]["entities"];
        var plantIds = placed.Where(p => (int)p["entity"] == 8015).Select(p => (int)p["id"]).OrderBy(p => p).ToArray();
        Require(plantIds.Length == 6 && plants.Select(p => p.PlacementId).OrderBy(p => p).SequenceEqual(plantIds),
            "Every official island gatherable must be mounted.");
        Require(!common.DestinyExploration.ReadState().CanExplore,
            "Island destiny exploration must retain its disabled official configuration.");
        var local = (JObject)source["entities"];
        var templates = (JObject)source["templates"];
        Require(!local.Properties().Any(p => p.Value["LoEntityPuzzleTerminalComponent"] != null)
            && !templates.Properties().Any(p => p.Value["StageResultEntityPushedComponent"] != null
                || p.Value["CharacterPositionOverlapDetectorComponent"] != null),
            "Empty island puzzle rules require evidence that no terminal, push or overlap entity exists.");
        var rules = (Array)OfficialMainlineMapInspection.Get(runtime, "puzzleRules");
        Require(rules != null && rules.Length == 0, "An omitted island puzzle catalog must normalize to an empty collection.");
        Debug.Log("MAP10_REGION_CATALOG_PASSED regions=5 gatherables=6 puzzleRules=0");
    }

    private static void Require(bool value, string message)
    { if (!value) throw new InvalidOperationException(message); }
}
