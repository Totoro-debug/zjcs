using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Offline.Home;

public static class HomeRandomRewardCyclesValidation
{
    static int checks;
    static string output;
    static void Need(bool value, string message) { if (!value) throw new Exception(message); checks++; }
    static OfflineHomeSave Clone(OfflineHomeSave save) => JsonUtility.FromJson<OfflineHomeSave>(JsonUtility.ToJson(save));
    static double Due(OfflineHomeSave save, int type) => save.RandomRewardClocks.Single(value => value.Type == type).NextRefreshUnixSeconds;
    static int Count(OfflineHomeSave save, int type) => save.RandomRewards.Count(value => value.ItemId > 0 && (value.Slot < 100 ? 1 : 2) == type);
    static OfflineHomeRandomRewardDefinition[] Catalog(bool variable = false)
    {
        return Enumerable.Range(0, 20).Select(index => new OfflineHomeRandomRewardDefinition {
            Slot = index < 12 ? index : 100 + index - 12, Type = index < 12 ? 1 : 2,
            MinimumIntervalSeconds = index < 12 ? 10 : 20,
            MaximumIntervalSeconds = variable ? (index < 12 ? 15 : 29) : (index < 12 ? 10 : 20),
            MaximumCount = index < 12 ? 9 : 6, Unlocked = true,
            Rewards = new List<OfflineHomeRewardChoice> {
                new OfflineHomeRewardChoice { ItemId = 50 + index, Count = 2, Weight = 1 },
                new OfflineHomeRewardChoice { ItemId = 150 + index, Count = 3, Weight = 3 }
            }
        }).ToArray();
    }
    static OfflineHomeSave Start(OfflineHomeRandomRewardDefinition[] catalog)
    {
        var save = new OfflineHomeSave { LastLocalUnixSeconds = 1000, RandomState = 73 };
        OfflineHomeRandomRewardCycles.Advance(save, catalog, 1000, 1000);
        return save;
    }
    static void CheckCycles()
    {
        var catalog = Catalog(); var save = Start(catalog);
        Need(save.RandomRewards.Count == 0 && Due(save, 1) == 1010 && Due(save, 2) == 1020,
            "A fresh save starts the original type clocks at now and does not fill its empty slots");
        OfflineHomeRandomRewardCycles.Advance(save, catalog, 1000, 1009.999);
        Need(save.RandomRewards.Count == 0, "A cycle cannot generate before its exact deadline");
        OfflineHomeRandomRewardCycles.Advance(save, catalog, 1009.999, 1010);
        Need(Count(save, 1) == 1 && Count(save, 2) == 0, "One due type generates exactly one eligible reward");
        OfflineHomeRandomRewardCycles.Advance(save, catalog, 1010, 1020);
        Need(Count(save, 1) == 2 && Count(save, 2) == 1, "Independent type clocks retain their own periods");
        var before = JsonUtility.ToJson(save);
        OfflineHomeRandomRewardCycles.Advance(save, catalog, 1020, 1020);
        Need(JsonUtility.ToJson(save) == before, "Repeated checkpoints cannot generate twice or consume RNG");

        foreach (bool variable in new[] { false, true })
        {
            catalog = Catalog(variable); var offline = Start(catalog); var live = Clone(offline);
            OfflineHomeRandomRewardCycles.Advance(offline, catalog, 1000, 5000);
            for (int time = 1001; time <= 5000; time++) OfflineHomeRandomRewardCycles.Advance(live, catalog, time - 1, time);
            Need(JsonUtility.ToJson(offline) == JsonUtility.ToJson(live), "Offline replay and live checkpoints retain the same rewards, clocks and random state");
            Need(Count(offline, 1) == 9 && Count(offline, 2) == 6, "Offline replay stops at the confirmed animal and leaf caps");
            Need(offline.RandomRewards.Select(value => value.Slot).Distinct().Count() == 15, "Every generated reward occupies its own original slot");
            before = JsonUtility.ToJson(offline);
            OfflineHomeRandomRewardCycles.Advance(offline, catalog, 5000, 5000000);
            Need(JsonUtility.ToJson(offline) == before, "A full type neither accumulates refresh debt nor rerolls its clock each frame");
            var claimed = offline.RandomRewards.First(value => value.Slot < 100); claimed.ItemId = 0; claimed.Count = 0;
            OfflineHomeRandomRewardCycles.ReleaseCapacity(offline, catalog, 1, 5000000);
            double due = Due(offline, 1);
            Need(due > 5000000 && Due(offline, 2) == 0, "Claiming a full type starts its retained next interval without waking the other type");
            OfflineHomeRandomRewardCycles.Advance(offline, catalog, 5000000, due - .001);
            Need(Count(offline, 1) == 8, "Time spent at capacity cannot immediately refill a claimed slot");
            OfflineHomeRandomRewardCycles.Advance(offline, catalog, due - .001, due);
            Need(Count(offline, 1) == 9, "The next genuine cycle fills one newly eligible slot");
        }

        catalog = Catalog(); foreach (var row in catalog) row.Unlocked = false;
        save = Start(catalog); OfflineHomeRandomRewardCycles.Advance(save, catalog, 1000, 9000);
        Need(save.RandomRewards.Count == 0, "Locked furniture slots cannot generate rewards");
        catalog[4].Unlocked = true; OfflineHomeRandomRewardCycles.Advance(save, catalog, 9000, 9000);
        Need(Due(save, 1) == 9010, "Becoming eligible starts a fresh period without debt from locked time");
        OfflineHomeRandomRewardCycles.Advance(save, catalog, 9000, 9010);
        Need(save.RandomRewards.Single().Slot == 4, "Only the eligible original slot can be selected");
        catalog[7].Unlocked = true; OfflineHomeRandomRewardCycles.Advance(save, catalog, 9010, 20000);
        Need(save.RandomRewards.Count == 1 && Due(save, 1) == 20010, "Opening another slot after no legal capacity cannot replay blocked cycles");

        catalog = Catalog(true); save = Start(catalog);
        Need(save.RandomRewardClocks.All(clock => clock.IntervalSeconds >= (clock.Type == 1 ? 10 : 20)
            && clock.IntervalSeconds < (clock.Type == 1 ? 15 : 29)), "Intervals use the original float range with an exclusive upper bound");
        before = JsonUtility.ToJson(save); double original = Due(save, 1);
        OfflineHomeRandomRewardCycles.Rewind(save, 2);
        Need(Due(save, 1) == original - 2, "The original fast-hang-up seconds adjustment reaches the type clock");
        Need(save.RandomState == Clone(JsonUtility.FromJson<OfflineHomeSave>(before)).RandomState, "Rewinding a clock consumes no random draws");

        save = new OfflineHomeSave { RandomState = 9 };
        OfflineHomeRandomRewardCycles.Advance(save, catalog, long.MaxValue, long.MaxValue);
        Need(save.RandomRewards.Count == 0 && save.RandomRewardClocks.All(clock => clock.NextRefreshUnixSeconds == double.MaxValue),
            "Unrepresentable future deadlines cannot loop or generate immediately at the time limit");
    }

    static OfflineHomeIncomeSession Open(string name, OfflineHomeRandomRewardDefinition[] catalog, long now)
        => OfflineHomeIncomeSession.Open(Path.Combine(output, name, "home.json"), new[] {
            new OfflineHomeIncomeDefinition { HangUpId = 1, OutputItemId = 50, Unlocked = false,
                Rule = new HangUpIncomeRule { LevelNum = 1, HourlyOutput = 0, MaxStoreHours = 1 } }
        },
            new Dictionary<int, long>(), new HashSet<int>(), catalog, now);
    static void CheckTransactions()
    {
        var catalog = Catalog(); var session = Open("transactions", catalog, 1000);
        Need(File.Exists(Path.Combine(output, "transactions/home.json")) && session.RandomRewards.Count == 0,
            "The real session persists a fresh type clock through LocalJsonSaveFile");
        session.AdvanceTo(1030); beforeRestart = JsonUtility.ToJson(session.Save);
        session = Open("transactions", catalog, 1030);
        Need(JsonUtility.ToJson(session.Save) == beforeRestart, "A cold read preserves every pending reward, type clock and RNG value");
        var reward = session.RandomRewards.First(); long amount = reward.Count; int item = reward.ItemId; int slot = reward.Slot;
        Need(session.CollectRandomReward(slot, "claim-once") && session.Save.Inventory.Single(value => value.ItemId == item).Count == amount,
            "The actual claim transaction grants the original amount to home inventory");
        var saved = JsonUtility.ToJson(session.Save);
        Need(!session.CollectRandomReward(slot, "claim-once") && JsonUtility.ToJson(session.Save) == saved,
            "A duplicate claim preserves the clock, inventory, RNG and receipts");
        session = Open("transactions", catalog, 1030);
        Need(session.Save.AppliedReceipts.Contains("claim-once") && session.Save.RandomRewards.Single(value => value.Slot == slot).ItemId == 0,
            "The saved claim cannot reappear after reopening the profile");

        session.AdvanceTo(9000); var full = session.RandomRewards.First(value => value.ItemId > 0 && value.Slot < 100);
        Need(session.CollectRandomReward(full.Slot, "full-claim") && Due(session.Save, 1) == 9010,
            "The real persisted full-cap claim starts a new type period");
        session = Open("transactions", catalog, 9000); session.AdvanceTo(9009);
        Need(Count(session.Save, 1) == 8, "Reopening a full-cap claim does not restore any accumulated debt");
        session.AdvanceTo(9010); Need(Count(session.Save, 1) == 9, "Cold restoration retains the next actual refill boundary");

        var rollback = Open("write-failure", catalog, 1000); rollback.AdvanceTo(1010);
        var held = Path.Combine(output, "held-write-failure"); var parent = Path.Combine(output, "write-failure");
        saved = JsonUtility.ToJson(rollback.Save); int chosen = rollback.RandomRewards.First().Slot;
        Directory.Move(parent, held); File.WriteAllText(parent, "This is an isolated test path blocker.");
        try {
            bool failed = false;
            try { failed = !rollback.CollectRandomReward(chosen, "must-not-commit"); } catch (IOException) { failed = true; }
            Need(failed && JsonUtility.ToJson(rollback.Save) == saved,
                "A failed real save write cannot consume a reward, clock, inventory grant or receipt");
        }
        finally { File.Delete(parent); Directory.Move(held, parent); }
        Need(JsonUtility.ToJson(Open("write-failure", catalog, 1010).Save) == saved, "Failed claims leave the previous on-disk save intact");

        var legacy = new OfflineHomeSave { LastLocalUnixSeconds = 1000, RandomState = 29, FastForwardCalendarVersion = 1 };
        legacy.RandomRewards.Add(new OfflineHomeRandomRewardSlot { Slot = 0, ItemId = 50, Count = 4, NextRefreshUnixSeconds = 1005 });
        legacy.RandomRewards.Add(new OfflineHomeRandomRewardSlot { Slot = 1, NextRefreshUnixSeconds = 1037 });
        legacy.AppliedReceipts.Add("legacy-receipt");
        var legacyPath = Path.Combine(output, "legacy/home.json"); Directory.CreateDirectory(Path.GetDirectoryName(legacyPath));
        string json = JsonUtility.ToJson(legacy).Replace("\"RandomRewardClockVersion\":0,", "").Replace("\"RandomRewardClocks\":[],", "");
        File.WriteAllText(legacyPath, json); var migrated = Open("legacy", catalog, 1000);
        Need(migrated.Save.RandomRewards.Single(value => value.Slot == 0).Count == 4
            && migrated.Save.AppliedReceipts.Contains("legacy-receipt") && Due(migrated.Save, 1) == 1037,
            "Legacy JSON keeps mature rewards, receipts and the earliest pending empty-slot deadline");
        migrated.AdvanceTo(1036); Need(Count(migrated.Save, 1) == 1, "Migrated future deadlines do not become immediately due");
        migrated.AdvanceTo(1037); Need(Count(migrated.Save, 1) == 2, "A migrated type generates only one reward at its carried deadline");

        var invalid = Clone(migrated.Save); invalid.RandomRewardClocks[0].IntervalSeconds = 0;
        var badPath = Path.Combine(output, "invalid/home.json"); Directory.CreateDirectory(Path.GetDirectoryName(badPath)); File.WriteAllText(badPath, JsonUtility.ToJson(invalid));
        bool rejected = false; try { Open("invalid", catalog, 1037); } catch (InvalidDataException) { rejected = true; }
        Need(rejected, "Corrupt persisted type clocks are rejected by the real save reader");

        var fastPath = Path.Combine(output, "fast-forward/home.json");
        var fast = OfflineHomeIncomeSession.Open(fastPath, new[] {
            new OfflineHomeIncomeDefinition { HangUpId = 1, FastHangUpId = 1, OutputItemId = 50,
                Unlocked = true, Rule = new HangUpIncomeRule { LevelNum = 1, HourlyOutput = 1, MaxStoreHours = 36 } }
        }, new Dictionary<int,long>(), new HashSet<int>(), catalog, 1000);
        double nextDue = Due(fast.Save, 1);
        var operation = fast.PrepareFastForwardOperation(1, new[] { 1 }, 1, false,
            new[] { new HomeCostEntry { itemId = 50, count = 1 } },
            Array.Empty<OfflineHomeFastForwardAutoIncrease>(), false, "fast-clock", true);
        Need(operation != null, "The actual fast-forward journal accepts the isolated paid request");
        Need(fast.CompleteFastForwardOperation("fast-clock", _ => false) == null && Due(fast.Save, 1) == nextDue,
            "A missing profile receipt cannot rewind a reward clock");
        Need(fast.CompleteFastForwardOperation("fast-clock", _ => true) != null && Due(fast.Save, 1) == nextDue - 1,
            "The actual fast-forward completion preserves the original AddSeconds(-hours) unit");
        Need(fast.CompleteFastForwardOperation("fast-clock", _ => true) == null && Due(fast.Save, 1) == nextDue - 1,
            "Replaying a completed fast-forward receipt cannot rewind the clock twice");

        var batch = Open("batch", catalog, 1000); batch.AdvanceTo(1030);
        var pair = batch.RandomRewards.Where(value => value.ItemId > 0).Take(2).ToArray();
        saved = JsonUtility.ToJson(batch.Save);
        Need(!batch.CollectRandomRewards(new[] { pair[0].Slot, 999 }, "bad-batch")
            && JsonUtility.ToJson(batch.Save) == saved, "An unavailable second slot prevents the entire real batch claim");
        Need(!batch.CollectRandomRewards(new[] { pair[0].Slot, pair[0].Slot }, "duplicate-batch")
            && JsonUtility.ToJson(batch.Save) == saved, "A repeated slot cannot be granted twice in a native request");
        long expected = pair.Sum(value => value.Count);
        Need(batch.CollectRandomRewards(pair.Select(value => value.Slot).ToArray(), "good-batch")
            && batch.Save.Inventory.Sum(value => value.Count) == expected,
            "The real native batch request grants all selected rewards in one transaction");
        Need(!batch.CollectRandomRewards(pair.Select(value => value.Slot).ToArray(), "good-batch"),
            "One persisted batch receipt prevents the entire request from being replayed");

        batch = Open("batch-overflow", catalog, 1000); batch.AdvanceTo(1030);
        pair = batch.RandomRewards.Where(value => value.ItemId > 0).Take(2).ToArray();
        var overflow = Clone(batch.Save); overflow.GrantSerial = 1;
        overflow.Inventory.Add(new OfflineHomeItemStack { ItemId = pair[1].ItemId, Count = long.MaxValue, Serial = 1 });
        File.WriteAllText(Path.Combine(output, "batch-overflow/home.json"), JsonUtility.ToJson(overflow));
        batch = Open("batch-overflow", catalog, 1030); saved = JsonUtility.ToJson(batch.Save);
        Need(!batch.CollectRandomRewards(pair.Select(value => value.Slot).ToArray(), "overflow-batch")
            && JsonUtility.ToJson(batch.Save) == saved, "Failure granting a later batch item rolls back earlier grants and all reward state");
        Need(JsonUtility.ToJson(Open("batch-overflow", catalog, 1030).Save) == saved,
            "The real on-disk batch failure preserves the complete previous save");
    }
    static string beforeRestart;
    static void CheckFurnitureEligibility(string folder)
    {
        var rules = OfficialHomeRules.Load(folder);
        var owner = new OfflineHomeProgression(rules);
        var session = Open("furniture", Catalog(), 1000);
        var context = new HomeConditionContext { Level = 100, ItemCount = _ => 0 };
        var initial = owner.BuildRandomRewardDefinitions(session, context);
        Need(initial.Length == 29 && initial.Where(value => value.Slot == 3 || value.Slot == 4
            || value.Slot >= 12 && value.Slot <= 15).All(value => !value.Unlocked),
            "The original vending-machine and goddess-statue slots require their actual furniture");
        Need(initial.Where(value => value.Slot != 3 && value.Slot != 4
            && (value.Slot < 12 || value.Slot > 15)).All(value => value.Unlocked),
            "Original None furniture limits leave ordinary slots eligible");
        session.Mutate("furniture-owned", save => save.Furniture.Add(new OfflineHomeFurnitureEntry { Type = 8, Owned = true }));
        var repaired = owner.BuildRandomRewardDefinitions(session, context);
        Need(repaired.Where(value => value.Slot == 3 || value.Slot == 4).All(value => value.Unlocked)
            && repaired.Where(value => value.Slot >= 12 && value.Slot <= 15).All(value => !value.Unlocked),
            "Repairing the vending machine opens its own slots without inventory-ID substitution");
        rules.BindFurniture(rules.Furniture.ToArray(), _ => true, type => type == 5);
        var selected = owner.BuildRandomRewardDefinitions(session, context);
        Need(selected.Where(value => value.Slot == 3 || value.Slot == 4).All(value => !value.Unlocked)
            && selected.Where(value => value.Slot >= 12 && value.Slot <= 15).All(value => value.Unlocked),
            "Bound official furniture predicates take precedence over stale saved ownership");
        Need(selected.Where(value => value.Type == 0).All(value => value.MinimumIntervalSeconds == 28800
            && value.MaximumIntervalSeconds == 32400 && value.MaximumCount == 9)
            && selected.Where(value => value.Type == 1).All(value => value.MinimumIntervalSeconds == 57600
            && value.MaximumIntervalSeconds == 64800 && value.MaximumCount == 6),
            "The actual reward catalog retains the original animal/leaf intervals and confirmed caps");
    }
    public static void Run()
    {
        var config = JsonUtility.FromJson<Config>(File.ReadAllText(Path.Combine(Application.dataPath, "Editor/HomeRandomRewardCyclesValidation/source.json")));
        output = Path.GetFullPath(config.output);
        Need(output.StartsWith(Path.GetFullPath(Path.Combine(Application.dataPath, "../../..")), StringComparison.OrdinalIgnoreCase)
            && File.Exists(Path.Combine(output, ".zjcs-validation.json")), "Use an owned validation workspace for every save and failure fixture");
        CheckCycles(); CheckTransactions(); CheckFurnitureEligibility(config.ruleFolder);
        Debug.Log("HOME_RANDOM_REWARD_CYCLES_PASSED: " + checks + " checks; original type timing, one reward per period, chronological replay, caps, real save/claim/restore and failed-write rollback");
    }
    [Serializable] sealed class Config { public string output; public string ruleFolder; }
}
