using System;
using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.HomeUI;
using Zjcs.Offline.Progression;

public static partial class HomeDelegateTaskRuntimeValidation
{
    static void CheckMaterials(OfflineMainlineProgressSession profile, string taskJson, string sourceJson)
    {
        var world = new OfflineHomeDelegateTaskWorldData(taskJson);
        var materials = new OfflineHomeDelegateTaskMaterialSources(sourceJson, world);
        string home = Resources.Load<TextAsset>("Home/home-rules-current").text;
        materials.VerifyHomeRules(home);
        Require(materials.MapFunctionType == 13 && world.MapOrder(11) == 2 && world.MapOrder(12) == 3,
            "Original material sources bind the selected home rules and map order");
        Throws<FormatException>(() => materials.VerifyHomeRules(home + " "));
        var model = JsonUtility.FromJson<OfflineMainlineSave>(JsonUtility.ToJson(profile.Save));
        model.World.Maps.Clear(); model.World.ActivatedGoddessRegions.Clear();
        model.Player.UnlockedMapClassIds.Clear();
        model.Player.UnlockedMapClassIds.Add(11);
        model.Player.Inventory.RemoveAll(value => value.ItemId == 43000);
        model.Player.Inventory.Add(new OfflineItemStack { ItemId = 43000, Count = 999 });
        Require(!materials.CanGet(43000, model, _ => false),
            "An owned material and unlocked map do not substitute for a visited source");
        foreach (int map in new[] { 11, 12 })
            model.World.Maps.Add(new OfflineMapProgress { MapClassId = map,
                Regions = world.RegionIds(map).Select(id => new OfflineRegionProgress { Region = id }).ToList() });
        Require(!materials.CanGet(43000, model, _ => false), "A visited private source is unavailable");
        var original = JObject.Parse(sourceJson);
        var item = ((JArray)original["items"]).Cast<JObject>().First(row => (int)row["ClassId"] == 43000);
        var location = (JObject)item["MapLocation"];
        var map11 = ((JArray)location["AreaDatas"]).Cast<JObject>().First(row => (int)row["MapClassId"] == 11);
        int sourceRegion = world.AreaToRegion(11, (int)map11["Areas"][0]);
        var sourceRegions = map11["Areas"].Values<int>().Select(area => world.AreaToRegion(11, area)).ToArray();
        int unrelated = world.RegionIds(11).First(id => !sourceRegions.Contains(id));
        model.World.ActivatedGoddessRegions.Add(new OfflineMapRegionKey { MapClassId = 11, Region = unrelated });
        Require(!materials.CanGet(43000, model, _ => false), "A different public region cannot expose this material");
        model.World.ActivatedGoddessRegions.Add(new OfflineMapRegionKey { MapClassId = 11, Region = sourceRegion });
        var calls = new List<int>();
        Require(materials.CanGet(43000, model, map => { calls.Add(map); return false; })
            && calls.SequenceEqual(new[] { 11, 11 }), "A public material source rechecks the selected map gate");
        int count = 0;
        Require(!materials.CanGet(43000, model, _ => ++count == 2) && count == 2,
            "A gate change on the final original recheck prevents acquisition");
        Require(!materials.CanGet(43000, model, _ => true), "A limited map does not qualify");
        Throws<NotSupportedException>(() => materials.CanGet(int.MaxValue, model, _ => false));
        Throws<ArgumentNullException>(() => materials.CanGet(43000, model, null));

        // Detached configuration probes exercise original boundary behavior;
        // they never replace runtime inputs or write the character fixture.
        Func<JObject, OfflineHomeDelegateTaskMaterialSources> variant = value =>
            new OfflineHomeDelegateTaskMaterialSources(value.ToString(), world);
        var changed = (JObject)original.DeepClone();
        var rule = ((JArray)changed["rewardRules"]).Cast<JObject>().First(row => (int)row["Id"] == 911);
        rule["Percent"] = 0; rule["Count"] = 0;
        Require(variant(changed).CanGet(43000, model, _ => false),
            "Original source probability uses positive weights even with zero percent and count");
        rule["WeightList"] = new JArray(0, 1400);
        Require(!variant(changed).CanGet(43000, model, _ => false), "A zero target weight does not qualify");
        rule["WeightList"] = new JArray(0, 0);
        Require(!variant(changed).CanGet(43000, model, _ => false), "A zero total weight does not qualify");
        rule["Condition"] = new JObject { ["_type"] = "NoneCondition" };
        Throws<NotSupportedException>(() => variant(changed));
        changed = (JObject)original.DeepClone();
        ((JArray)changed["items"])[0]["NationSources"] = new JArray(new JObject());
        Throws<NotSupportedException>(() => variant(changed));
        changed = (JObject)original.DeepClone();
        var changedItem = ((JArray)changed["items"]).Cast<JObject>().First(row => (int)row["ClassId"] == 43000);
        var map12 = ((JArray)location["AreaDatas"]).Cast<JObject>().First(row => (int)row["MapClassId"] == 12);
        changedItem["MapLocation"]["AreaDatas"] = new JArray(map12.DeepClone(), map11.DeepClone());
        model.Player.UnlockedMapClassIds.Add(12);
        model.World.ActivatedGoddessRegions.Add(new OfflineMapRegionKey {
            MapClassId = 12, Region = world.AreaToRegion(12, (int)map12["Areas"][0]) });
        calls.Clear();
        Require(variant(changed).CanGet(43000, model, map => { calls.Add(map); return false; })
            && calls.SequenceEqual(new[] { 12, 11, 11 }),
            "Original initial order zero can select a lower second map; do not silently sort candidates");
        changedItem["MapLocation"]["AreaDatas"][0]["Areas"] = new JArray();
        calls.Clear();
        Require(variant(changed).CanGet(43000, model, map => { calls.Add(map); return false; })
            && calls.SequenceEqual(new[] { 12, 12 }), "An empty-area source stops map selection immediately");
        changedItem["MapLocation"]["RuleIds"] = new JArray();
        Require(!variant(changed).CanGet(43000, model, _ => false), "A source with no reward rules does not qualify");

        var configuration = ScriptableObject.CreateInstance<OfficialCurrentHomeRuleAssetCatalog>();
        try {
            configuration.configuration = Resources.Load<TextAsset>("Home/home-rules-current");
            var partners = OfficialPartnerCatalog.Parse(Resources.Load<TextAsset>("Partners/partner-rules").text,
                Resources.Load<TextAsset>("Partners/partner-properties").text);
            var eligibility = new OfflineHomeDelegateTaskEligibility(configuration, partners, _ => false, world, materials);
            model.Player.SubRank = 1; model.Player.Level = 999;
            int cap = configuration.Rows("system_level_limit").Where(row => Convert.ToInt32(row["PlayerBlessLevel"]) == 0
                && Convert.ToInt32(row["SubRank"]) == 1).Max(row => Convert.ToInt32(row["PlayerLevel"]));
            var context = eligibility.For(model);
            Require(context.Level() == cap && cap < model.Player.Level,
                "Real shared qualification uses the subrank base-level cap instead of raw player level");
            Require(context.ItemCount(43000) == 999 && context.CanGetItem(43000) && context.RegionActive(11, sourceRegion),
                "The real qualification factory binds inventory, original material sources and actual public regions");
            model.Player.Level = 1;
            Require(context.Level() == 1, "Qualification reads changes on its current transaction candidate");
            model.Player.CharacterProperties.NpcFriendships.RemoveAll(value => value.NpcClassId == 10501);
            model.Player.CharacterProperties.NpcFriendships.Add(new OfflineNpcFriendship { NpcClassId = 10501, Level = 1 });
            if (!model.World.ActivatedGoddessRegions.Any(value => value.MapClassId == 11 && value.Region == 0))
                model.World.ActivatedGoddessRegions.Add(new OfflineMapRegionKey { MapClassId = 11, Region = 0 });
            var reader = new OfflineHomeDelegateTaskConditions(OfflineHomeDelegateTaskData.Load(taskJson), context);
            var pending = OfflineHomeDelegateTaskRefresh.Prepare(new OfflineHomeDelegateTaskRefresh.State(),
                OfflineHomeDelegateTaskData.Load(taskJson), new DateTime(2026, 12, 1, 6, 0, 0, DateTimeKind.Local),
                OfflineRefreshClock.DayStart, reader.IsMet, () => 7391);
            Require(pending != null && pending.Tasks.Count == 10,
                "Original definitions can draw ten daily tasks using actual save qualification owners");
        }
        finally { UnityEngine.Object.DestroyImmediate(configuration); }
    }
}
