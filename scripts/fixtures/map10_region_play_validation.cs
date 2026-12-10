using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEngine;
using Zjcs.Offline.HomeExperienceUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.World;
using Zjcs.Presentation.World;

public static class Map10RegionPlayValidation
{
    const BindingFlags Flags = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic;
    static object Read(object owner, string name) => owner.GetType().GetField(name, Flags).GetValue(owner);
    static object Call(object owner, string name, params object[] args) => owner.GetType().GetMethods(Flags)
        .Single(method => method.Name == name && !method.ContainsGenericParameters && method.GetParameters().Length == args.Length
            && method.GetParameters().Select((p, i) => args[i] == null || p.ParameterType.IsInstanceOfType(args[i])).All(value => value))
        .Invoke(owner, args);
    static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); }
    static int checkedRegion;
    static int[] checkedPlants;
    static long wheat, stamina;
    static int progress;
    static bool publicRegion;
    static MapGridPoint savedPosition;

    public static IEnumerator Check(OfficialMainlineMapRuntime runtime, int region)
    {
        Require(region >= 0 && region < 5 && runtime.AutoStartPaused && !(bool)Read(runtime, "storyRunning"),
            "Run each region through the real map after the initial guides, with unrelated stories paused");
        checkedRegion = region;
        var common = runtime.CommonModules;
        Require(common.IsReady, "The native map, original shared world and camera are ready");
        Map10RegionCatalogValidation.Check(runtime);
        Map10StoryConditionValidation.Check(runtime);
        var session = (OfflineMainlineProgressSession)Read(runtime, "progressionSave");
        var all = ((IDictionary)Read(runtime, "mapEntities")).Values.Cast<object>().ToArray();
        var sourceLevel = common.RegionLevels.ReadLevel(region);
        Require(sourceLevel.Level == new[] { 1, 3, 5, 7, 10 }[region] && sourceLevel.SubRank == 1,
            "The region uses its authored content level and subrank: 10:" + region);
        var unlock = common.RegionUnlocks.ReadUnlock(region);
        Require(unlock.AccessibleConditionId == (region == 0 ? 0 : 1200 + region), "Original per-region unlock condition identity");
        if (region > 0) Require(!unlock.ConditionMet && !unlock.CanEnter, "The next region starts locked before its predecessor is complete");

        // Other region interactions and combat are controlled prerequisites of
        // this eight-module scenario. They are never reported as played here.
        foreach (object entity in all.Where(e => (int)Read(e, "Region") < region)) Call(runtime, "CompleteEntity", entity);
        Call(runtime, "RefreshEntityActivity");
        long exp = OfflineHomeExperienceConfiguration.LoadDefault().CreateTables().LevelExpParser.GetExp(1, sourceLevel.Level);
        var growth = (OfflineCharacterProgressionService)Read(runtime, "progression");
        if (session.Save.Player.Experience < exp)
            Require(growth.AwardExperience(exp - session.Save.Player.Experience, "map10-region-play:" + region).IsApplied,
                "Prepare player level through the actual progression service");
        yield return null;
        Require(common.RegionUnlocks.ReadUnlock(region).CanEnter, "The actual predecessor condition permits this region");
        Require(!common.Statues.ReadEntities().Any(e => e.Region == region)
            && !common.Mechanisms.ReadEntities().Any(e => e.Region == region)
            && !common.Ores.ReadEntities().Any(e => e.Region == region), "The original region has no statue, listed mechanism or ore placements");
        Require(!common.DestinyExploration.ReadState().CanExplore && !common.DestinyExploration.TryOpenConfirmation(1),
            "Original CanExplore=false rejects an executable destiny-exploration request");

        checkedPlants = new[] { new[] { 111, 112 }, Array.Empty<int>(), new[] { 308, 309 }, new[] { 414, 415 }, Array.Empty<int>() }[region];
        var plants = common.Gatherables.ReadEntities().Where(p => p.Region == region).ToArray();
        Require(plants.Select(p => p.PlacementId).OrderBy(id => id).SequenceEqual(checkedPlants)
            && plants.All(p => p.EntityClassId == 8015 && p.Active), "All authored uncollected 青禾 sites are present in this region");
        // Clear this scenario's other authored interactions as controlled
        // prerequisites too; a gathering check must not silently bypass their
        // real blocking bodies or replace production pathfinding.
        foreach (object entity in all.Where(e => (int)Read(e, "Region") == region
            && !checkedPlants.Contains((int)Read(e, "PlacementId")))) Call(runtime, "CompleteEntity", entity);
        Call(runtime, "RefreshEntityActivity"); yield return null;
        stamina = session.InventoryCount(57);
        foreach (int id in checkedPlants)
        {
            var entity = all.Single(e => (int)Read(e, "PlacementId") == id);
            var dependencies = ((int[])Read(entity, "LockedByEntityGroups") ?? Array.Empty<int>())
                .Concat((int[])Read(entity, "LockConditionEntityIds") ?? Array.Empty<int>()).ToArray();
            foreach (var predecessor in all.Where(e => dependencies.Contains((int)Read(e, "PlacementId")))) Call(runtime, "CompleteEntity", predecessor);
            Call(runtime, "RefreshEntityActivity"); yield return null;
            Require(!common.Gatherables.ReadEntities().Single(p => p.PlacementId == id).Locked, "The gatherable's original prerequisites are met");
            yield return Approach(runtime, (MapGridPoint)Read(entity, "Grid"));
            yield return Pan(runtime);
            long before = session.InventoryCount(8101);
            Require(common.Gatherables.TryInteract(id), "The public gatherable entry queues original movement and collection: " + id);
            float deadline = Time.realtimeSinceStartup + 30;
            while (common.Gatherables.ReadEntities().Single(p => p.PlacementId == id).Active)
            { Require(Time.realtimeSinceStartup < deadline, "Actual navigation reaches and collects the plant: " + id); yield return null; }
            Require(session.InventoryCount(8101) > before && session.InventoryCount(57) == stamina,
                "Collection grants the confirmed 青禾 reward without mining-stamina cost");
            Require(!common.Gatherables.TryInteract(id), "The completed site cannot award a second time");
            yield return new WaitForSeconds(.5f);
            yield return Capture("map10-region-" + region + "-plant-" + id + ".png");
        }
        if (checkedPlants.Length == 0) yield return EnterRegion(runtime, region);
        savedPosition = (MapGridPoint)Read(Read(runtime, "navigation"), "currentGrid");
        Require(common.RegionMap.RegionAt(savedPosition) == region, "The actual player enters the checked region through original navigation");
        var state = common.RegionMap.ReadRegions().Single(r => r.Region == region);
        progress = state.Progress; publicRegion = state.IsPublic;
        wheat = session.InventoryCount(8101);
        yield return Pan(runtime);
        yield return Capture("map10-region-" + region + "-entered.png");
        Debug.Log("MAP10_REGION_" + region + "_EIGHT_MODULES_PASSED");
    }

    static int[][] Plan(OfficialMainlineMapRuntime runtime, MapGridPoint target)
    {
        var planner = typeof(Map10SavingChickValidation).GetMethod("PlanVisibleApproach", BindingFlags.Static | BindingFlags.NonPublic);
        return (int[][])planner.Invoke(null, new[] { (object)runtime, Read(runtime, "mainlineSharedWorld"), Read(runtime, "regions"),
            Read(Read(runtime, "navigation"), "currentGrid"), target });
    }
    static IEnumerator Walk(OfficialMainlineMapRuntime runtime, MapGridPoint target) =>
        (IEnumerator)typeof(Map10ChickFlightValidation).GetMethod("Walk", BindingFlags.Static | BindingFlags.NonPublic)
            .Invoke(null, new object[] { runtime, target });
    static IEnumerator Pan(OfficialMainlineMapRuntime runtime) =>
        (IEnumerator)typeof(Map10ChickFlightValidation).GetMethod("PanToPlayer", BindingFlags.Static | BindingFlags.NonPublic).Invoke(null, new object[] { runtime });
    static IEnumerator Approach(OfficialMainlineMapRuntime runtime, MapGridPoint grid)
    {
        foreach (var target in new[] { new MapGridPoint(grid.X - 1, grid.Y), new MapGridPoint(grid.X + 1, grid.Y),
            new MapGridPoint(grid.X, grid.Y - 1), new MapGridPoint(grid.X, grid.Y + 1) })
        {
            if (((MapGridPoint)Read(Read(runtime, "navigation"), "currentGrid")).Equals(target)) yield break;
            int[][] route = Plan(runtime, target);
            if (route?.Length > 0 && route.Last()[0] == target.X && route.Last()[1] == target.Y)
            { yield return Walk(runtime, target); yield break; }
        }
        throw new InvalidOperationException("Original geometry has no reachable gathering approach at " + grid.X + "," + grid.Y);
    }
    static IEnumerator EnterRegion(OfficialMainlineMapRuntime runtime, int region)
    {
        var origin = (MapGridPoint)Read(Read(runtime, "navigation"), "currentGrid");
        var map = (OfficialWorldMapSession)Read(runtime, "session");
        var candidates = new List<MapGridPoint>();
        for (int y = 0; y < map.Definition.Navigation.Height; y++)
            for (int x = 0; x < map.Definition.Navigation.Width; x++)
                if (runtime.CommonModules.RegionMap.RegionAt(new MapGridPoint(x, y)) == region) candidates.Add(new MapGridPoint(x, y));
        foreach (var target in candidates.OrderBy(p => Math.Abs(p.X - origin.X) + Math.Abs(p.Y - origin.Y)))
        {
            var route = Plan(runtime, target);
            if (route?.Length > 0 && route.Last()[0] == target.X && route.Last()[1] == target.Y)
            { yield return Walk(runtime, target); yield break; }
        }
        throw new InvalidOperationException("The actual map has no navigable entrance to region " + region);
    }
    static IEnumerator Capture(string file)
    {
        yield return new WaitForEndOfFrame();
        ScreenCapture.CaptureScreenshot(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), file));
        yield return new WaitForEndOfFrame();
    }
    public static void VerifyRestored(OfficialMainlineMapRuntime runtime)
    {
        var common = runtime.CommonModules;
        var session = (OfflineMainlineProgressSession)Read(runtime, "progressionSave");
        var state = common.RegionMap.ReadRegions().Single(r => r.Region == checkedRegion);
        Require(common.IsReady && state.Progress == progress && state.IsPublic == publicRegion
            && common.RegionUnlocks.ReadUnlock(checkedRegion).CanEnter, "Cold reopen restores actual regional progress, visibility and access");
        foreach (int id in checkedPlants) Require(!common.Gatherables.ReadEntities().Single(p => p.PlacementId == id).Active,
            "Cold reopen preserves the collected plant: " + id);
        var position = (MapGridPoint)Read(Read(runtime, "navigation"), "currentGrid");
        Require(position.Equals(savedPosition) && session.InventoryCount(8101) == wheat && session.InventoryCount(57) == stamina,
            "Cold reopen restores actual movement, inventory and stamina without duplicate awards");
        Debug.Log("MAP10_REGION_" + checkedRegion + "_RESTORE_PASSED");
    }
}
