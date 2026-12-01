using System;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.Progression;

public static partial class HomeDelegateTaskRuntimeValidation
{
    static void Throws<T>(Action action) where T : Exception
    { try { action(); } catch (T) { checks++; return; } throw new Exception("Expected " + typeof(T).Name); }

    static void CheckWorld(OfflineMainlineProgressSession profile, string json)
    {
        var data = new OfflineHomeDelegateTaskWorldData(json);
        var raw = JObject.Parse(json);
        Require(data.AreaToRegion(11, 0) == 0 && data.AreaToRegion(int.MaxValue, 0) == -1
            && data.AreaToRegion(11, int.MaxValue) == -1, "Original map-area-region identity and missing-area result");
        int calls = 0;
        Require(data.CanFightMonster(3204, (map, region) => { calls++; return map == 11 && region == 0; }) && calls == 1,
            "Monster availability uses the first active original public area and short circuits");
        Require(!data.CanFightMonster(3210, (_, __) => throw new Exception("Absent original public mapping"))
            && !data.CanFightMonster(int.MaxValue, (_, __) => throw new Exception("Unknown monster")),
            "No original public distribution means unavailable without inventing a map");
        var model = JsonUtility.FromJson<OfflineMainlineSave>(JsonUtility.ToJson(profile.Save));
        model.World.Maps.Clear(); model.World.ActivatedGoddessRegions.Clear();
        if (!model.Player.UnlockedMapClassIds.Contains(11)) model.Player.UnlockedMapClassIds.Add(11);
        Require(!data.IsPublicRegion(model.World, 11, 0), "Unlocking a map alone cannot initialize its region visibility");
        var visited = new OfflineMapProgress { MapClassId = 11,
            Regions = data.RegionIds(11).Select(id => new OfflineRegionProgress { Region = id }).ToList() };
        model.World.Maps.Add(visited);
        Require(!data.IsPublicRegion(model.World, 11, 0), "A visited ordinary map starts with its original private default");
        model.World.ActivatedGoddessRegions.Add(new OfflineMapRegionKey { MapClassId = 11, Region = 0 });
        Require(data.IsPublicRegion(model.World, 11, 0) && !data.IsPublicRegion(model.World, 11, 1)
            && !data.IsPublicRegion(model.World, 11, -1) && !data.IsPublicRegion(model.World, 11, int.MaxValue),
            "Only the saved activated region becomes public; invalid indices remain unavailable");
        Require(data.CanFightMonster(3204, (map, region) => data.IsPublicRegion(model.World, map, region)),
            "Monster acquisition reads actual local public-region state");
        // The selected default-public maps have no static region rows. Exercise
        // this generic branch with an explicit detached configuration fixture.
        var publicDefaultFixture = (JObject)raw.DeepClone();
        ((JArray)publicDefaultFixture["worldMaps"]).Cast<JObject>().First(row => (int)row["ClassId"] == 11)["IsDefaultPublicMap"] = true;
        Require(new OfflineHomeDelegateTaskWorldData(publicDefaultFixture.ToString()).IsPublicRegion(model.World, 11, 1),
            "A configured default-public visited region needs no invented goddess activation");
        var last = visited.Regions.Last(); visited.Regions.RemoveAt(visited.Regions.Count - 1);
        Throws<InvalidOperationException>(() => data.IsPublicRegion(model.World, 11, 0));
        visited.Regions.Add(last);
        model.World.Maps.Add(new OfflineMapProgress { MapClassId = 91,
            Regions = data.RegionIds(91).Select(id => new OfflineRegionProgress { Region = id }).ToList() });
        Throws<NotSupportedException>(() => data.IsPublicRegion(model.World, 91, 0));
        model.Player.Level = 38;
        model.Player.CharacterProperties.NpcFriendships.RemoveAll(value => value.NpcClassId == 10501);
        model.Player.CharacterProperties.NpcFriendships.Add(new OfflineNpcFriendship { NpcClassId = 10501, Level = 7 });
        var item = model.Player.Inventory.First(value => value.Count > 0);
        int queried = 0;
        var context = data.CreateContext(model, player => Math.Min(27, player.Level), id => { queried = id; return id == 43000; });
        Require(context.Level() == 27 && context.ItemCount(item.ItemId) == item.Count
            && context.NpcFriendshipLevel(10501) == 7 && context.NpcFriendshipLevel(int.MaxValue) == 0,
            "Acquisition uses the supplied base-level owner and actual inventory and friendship records");
        item.Count++;
        Require(context.ItemCount(item.ItemId) == item.Count && context.RegionActive(11, 0) && context.CanFightMonster(3204),
            "The context reads the transaction candidate instead of a stale profile object");
        Require(context.CanGetItem(43000) && queried == 43000 && !context.CanGetItem(43001) && queried == 43001,
            "Item availability remains an explicit real source-owner dependency");
        Throws<ArgumentNullException>(() => data.CreateContext(model, null, _ => true));
        Throws<ArgumentNullException>(() => data.CreateContext(model, _ => 1, null));
        var detached = JObject.Parse(json);
        ((JArray)detached["worldRegions"][0]["Areas"]).Add(detached["worldRegions"][0]["Areas"][0].DeepClone());
        Throws<ArgumentException>(() => new OfflineHomeDelegateTaskWorldData(detached.ToString()));
        detached = JObject.Parse(json);
        detached["monsterAreas"] = new JArray(new JObject { ["MonsterId"] = 7, ["Maps"] = new JArray(
            new JObject { ["MapClassId"] = int.MaxValue, ["Areas"] = new JArray(0) },
            new JObject { ["MapClassId"] = 11, ["Areas"] = new JArray(0) }) });
        calls = 0;
        Require(new OfflineHomeDelegateTaskWorldData(detached.ToString()).CanFightMonster(7, (map, region) => { calls++; return true; })
            && calls == 1, "An unmapped area is skipped before querying region availability");
    }
}
