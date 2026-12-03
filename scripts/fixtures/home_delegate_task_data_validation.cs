using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using Zjcs.Offline.HomeHudUI;

public static class DelegateCheck
{
    static int checks;
    static void Require(bool value, string reason)
    { if (!value) throw new Exception(reason); checks++; }
    static long Next(Queue<long> draws, long bound)
    { var value = draws.Dequeue(); Require(value >= 0 && value < bound, "Fixture draw fits the requested bound"); return value; }
    static JObject Task(int id, int group, bool available = true) => new JObject {
        ["ClassId"] = id, ["GroupId"] = group, ["Order"] = 10, ["TaskType"] = 6,
        ["AcceptMultiple"] = true, ["RepeatAccept"] = true, ["IsUnlimit"] = false,
        ["CompletedTimes"] = 1, ["Duration"] = 0,
        ["AcquestCondition"] = new JObject { ["_type"] = "FixtureCondition", ["met"] = available }
    };
    static JObject Fixture() => new JObject {
        ["manifest"] = "911_156995", ["tasks"] = new JArray(Task(10, 5), Task(11, 5, false), Task(12, 5), Task(20, 7)),
        ["conditions"] = new JArray(new JObject { ["ClassId"] = 1, ["Condition"] = new JObject { ["_type"] = "NoneCondition" } }),
        ["rewardRules"] = new JArray(), ["levelNumbers"] = new JArray(),
        ["ruleTips"] = new JArray(new JObject { ["RuleKey"] = "CommissionTaskRule", ["Order"] = 1 },
            new JObject { ["RuleKey"] = "CommissionTaskRule", ["Order"] = 0 }),
        ["texts"] = new JArray(new[] { 10, 11, 12, 20 }.SelectMany(id => new[] { "title", "progress" }
            .Select(suffix => new JObject { ["key"] = $"task_{id}_{suffix}", ["text"] = "Original " + suffix }))
            .Concat(new[] { 0, 1 }.Select(order => new JObject {
                ["key"] = $"rule_tip_CommissionTaskRule_{order}", ["text"] = "Original rule " + order }))),
        ["taskSettings"] = new JObject {
            ["DelegateTaskInitCompleteCount"] = 4, ["DelegateTaskRefreshCount"] = 10,
            ["DelegateTaskMaxCount"] = 100, ["DelegateTaskAddCountItemId"] = 117,
            ["DelegateTaskRefreshWeights"] = new JObject { ["5"] = 2, ["7"] = 3, ["99"] = 100 }
        }
    };
    static void Throws<T>(Action action) where T : Exception
    { try { action(); } catch (T) { checks++; return; } throw new Exception("Expected " + typeof(T).Name); }
    public static int Main(string[] args)
    {
        var fixture = Fixture();
        var data = OfflineHomeDelegateTaskData.Load(fixture.ToString());
        foreach (var pair in new[] { (0L, 0L, 10), (1L, 1L, 12), (2L, 0L, 20), (4L, 0L, 20) }) {
            var draws = new Queue<long>(new[] { pair.Item1, pair.Item2 });
            var selected = data.Draw(row => (bool)row["met"], bound => Next(draws, bound));
            Require(selected.ClassId == pair.Item3 && draws.Count == 0, "Weighted group and uniform member boundaries");
        }
        bool drew = false;
        Require(data.Draw(_ => false, _ => { drew = true; return 0; }) == null && !drew,
            "No eligible group consumes no random draw or creates an instance");
        Throws<ArgumentOutOfRangeException>(() => data.Draw(_ => true, bound => bound));
        Throws<ArgumentOutOfRangeException>(() => data.Draw(_ => true, _ => -1));
        Throws<InvalidOperationException>(() => data.Draw(_ => throw new InvalidOperationException("unbound"), _ => 0));
        var copy = data.Task(10).CopyOriginalRow(); copy["ClassId"] = -1;
        Require(data.Task(10).ClassId == 10, "Callers cannot mutate the stored official task");
        var settings = data.CopySettings(); settings["DelegateTaskInitCompleteCount"] = 999;
        Require(data.InitialCompleteCount == 4, "Callers cannot mutate stored refresh rules");
        data.Draw(row => { row["met"] = false; return false; }, _ => 0);
        Require(data.Draw(row => (bool)row["met"], _ => 0).ClassId == 10, "Condition callbacks receive detached definitions");
        var invalid = Fixture(); invalid["tasks"][0]["AcceptMultiple"] = false;
        Throws<FormatException>(() => OfflineHomeDelegateTaskData.Load(invalid.ToString()));
        invalid = Fixture(); invalid["taskSettings"]["DelegateTaskRefreshWeights"]["5"] = -1;
        Throws<FormatException>(() => OfflineHomeDelegateTaskData.Load(invalid.ToString()));
        var actual = OfflineHomeDelegateTaskData.Load(File.ReadAllText(args[0]));
        Require(actual.Tasks.Count == 3309 && actual.InitialCompleteCount == 4 && actual.RefreshCount == 10
            && actual.MaximumCount == 100 && actual.AddCountItemId == 117, "Current official payload and refresh constants");
        var raw = JObject.Parse(File.ReadAllText(args[0]));
        var eligible = new HashSet<int>(actual.Tasks.Where(task => task.GroupId == 5104).Select(task => task.ClassId));
        var original = ((JArray)raw["tasks"]).Cast<JObject>().First(row => eligible.Contains((int)row["ClassId"]));
        var selectedActual = actual.Draw(row => JToken.DeepEquals(row, original["AcquestCondition"]), _ => 0);
        Require(selectedActual != null, "Original composite acquisition callback reaches a configured weighted group");
        Require(actual.CopyLevelNumber(6)["Nums"].Any(), "Original reward subrank scaling is retained");
        var expectedTexts = ((JArray)raw["texts"]).Cast<JObject>()
            .ToDictionary(row => (string)row["key"], row => (string)row["text"]);
        Require(actual.Tasks.All(task => actual.Text(task.TitleKey) == expectedTexts[task.TitleKey]
                && actual.Text(task.ProgressKey) == expectedTexts[task.ProgressKey]),
            "Every original delegate title and progress description retains its official text");
        invalid = Fixture(); ((JArray)invalid["texts"]).RemoveAt(0);
        Throws<FormatException>(() => OfflineHomeDelegateTaskData.Load(invalid.ToString()));
        Require(data.RuleTitleKey == "rule_tip_CommissionTaskRule_0"
            && data.RuleTipKeys.SequenceEqual(new[] { "rule_tip_CommissionTaskRule_1" }),
            "Rule title and body follow original order independently of serialization order");
        Require(actual.RuleTipKeys.Count == 6 && actual.Text(actual.RuleTitleKey) == expectedTexts[actual.RuleTitleKey]
            && actual.RuleTipKeys.All(key => actual.Text(key) == expectedTexts[key]),
            "Every original commission rule and unresolved language placeholder is preserved");
        invalid = Fixture(); ((JArray)invalid["texts"]).RemoveAt(((JArray)invalid["texts"]).Count - 1);
        Throws<FormatException>(() => OfflineHomeDelegateTaskData.Load(invalid.ToString()));
        invalid = Fixture(); invalid["ruleTips"][0]["Order"] = 0;
        Throws<FormatException>(() => OfflineHomeDelegateTaskData.Load(invalid.ToString()));
        invalid = Fixture(); ((JArray)invalid["ruleTips"]).RemoveAt(1);
        Throws<FormatException>(() => OfflineHomeDelegateTaskData.Load(invalid.ToString()));
        checks += DelegateRefreshCheck.Run(actual);
        checks += DelegateStatusCheck.Run(actual);
        checks += DelegateRewardPreviewCheck.Run(actual);
        checks += DelegateRewardSnapshotCheck.Run(actual);
        CheckDailyRecord();
        CheckAcquisition(data, actual);
        Console.WriteLine("HOME_DELEGATE_TASK_DATA_RUNTIME_PASSED " + checks);
        return 0;
    }

    static void CheckDailyRecord()
    {
        var beforeBoundary = new DateTime(2026, 12, 1, 4, 59, 59);
        var afterBoundary = beforeBoundary.AddSeconds(1);
        bool SameDay(DateTime left, DateTime right) => left.AddHours(-5).Date == right.AddHours(-5).Date;
        var state = new OfflineHomeDelegateTaskDailyRecord.State {
            CompletedCount = 2, ExtraCount = 5, LastUpdate = beforeBoundary };
        Require(OfflineHomeDelegateTaskDailyRecord.Completed(state, beforeBoundary, SameDay) == 2
            && OfflineHomeDelegateTaskDailyRecord.Extra(state, beforeBoundary, SameDay) == 5
            && OfflineHomeDelegateTaskDailyRecord.Remaining(state, beforeBoundary, 4, SameDay) == 7,
            "Same-day counters preserve the original remaining-count formula");
        Require(OfflineHomeDelegateTaskDailyRecord.Completed(state, afterBoundary, SameDay) == 0
            && OfflineHomeDelegateTaskDailyRecord.Extra(state, afterBoundary, SameDay) == 3
            && OfflineHomeDelegateTaskDailyRecord.Remaining(state, afterBoundary, 4, SameDay) == 7,
            "A shared refresh boundary resets completions and carries only unused extra count");
        var next = OfflineHomeDelegateTaskDailyRecord.Update(state, afterBoundary, SameDay, 1, 2);
        Require(next.CompletedCount == 1 && next.ExtraCount == 5 && next.LastUpdate == afterBoundary,
            "Refresh precedes completion and extra-count increments");
        Require(state.CompletedCount == 2 && state.ExtraCount == 5 && state.LastUpdate == beforeBoundary,
            "Projection cannot mutate saved state before its transaction commits");
        var same = OfflineHomeDelegateTaskDailyRecord.Update(next, afterBoundary.AddMinutes(1), SameDay, 1);
        Require(same.CompletedCount == 2 && same.ExtraCount == 5 && same.LastUpdate == afterBoundary,
            "Same-day updates retain the original refresh timestamp");
        state.CompletedCount = 9;
        Require(OfflineHomeDelegateTaskDailyRecord.Extra(state, afterBoundary, SameDay) == 0
            && OfflineHomeDelegateTaskDailyRecord.Remaining(state, beforeBoundary, 4, SameDay) == 0,
            "Spent extra counts do not carry and negative remaining counts clamp to zero");
        Require(!OfflineHomeDelegateTaskDailyRecord.CanFinishMore(state, beforeBoundary, 4, false, SameDay)
            && OfflineHomeDelegateTaskDailyRecord.CanFinishMore(state, beforeBoundary, 4, true, SameDay),
            "A real add-count item preserves the original completion-eligibility branch");
        Require(OfflineHomeDelegateTaskDailyRecord.CanContinueMore(state, beforeBoundary, 4, false, 99, 100, SameDay)
            && !OfflineHomeDelegateTaskDailyRecord.CanContinueMore(state, beforeBoundary, 4, false, 100, 100, SameDay),
            "At exhausted completion quota, active-instance capacity controls continuation");
    }

    static void CheckAcquisition(OfflineHomeDelegateTaskData fixture, OfflineHomeDelegateTaskData actual)
    {
        var calls = new List<int>();
        var context = new OfflineHomeDelegateTaskConditionContext {
            Level = () => 38, ItemCount = id => id == 10 ? 7 : 0,
            NpcFriendshipLevel = _ => 2, RegionActive = (map, region) => map == 17 && region == 21,
            CanGetItem = id => { calls.Add(id); return id != 2; },
            CanFightMonster = id => { calls.Add(id); return id != 2; }
        };
        var conditions = new OfflineHomeDelegateTaskConditions(fixture, context);
        Require(conditions.IsMet(JObject.Parse(@"{'_type':'LevelCondition','Level':38,'Op':'>='}"))
            && !conditions.IsMet(JObject.Parse(@"{'_type':'LevelCondition','Level':38,'Op':'>'}")),
            "Level acquisition preserves the actual comparison boundary");
        foreach (var pair in new[] { (">", false), ("<", false), ("=", true), ("<=", true), ("!=", false), (">=", true) }) {
            var row = JObject.Parse(@"{'_type':'HasItemCondition','ClassId':10,'Count':7}"); row["Op"] = pair.Item1;
            Require(conditions.IsMet(row) == pair.Item2, "Original item-count comparison: " + pair.Item1);
        }
        var friendship = JObject.Parse(@"{'_type':'NpcFriendshipLevelCondition','NpcClassId':1,'FriendshipLevel':2,'IsReverse':false}");
        Require(conditions.IsMet(friendship), "Friendship equality satisfies its normal boundary");
        friendship["IsReverse"] = true;
        Require(!conditions.IsMet(friendship), "Reversed friendship requires strictly lower level");
        friendship["FriendshipLevel"] = 3;
        Require(conditions.IsMet(friendship), "Reversed friendship includes lower values");
        Require(conditions.IsMet(JObject.Parse(@"{'_type':'MapRegionActivedCondition','MapClassId':17,'Region':21}"))
            && !conditions.IsMet(JObject.Parse(@"{'_type':'MapRegionActivedCondition','MapClassId':17,'Region':20}")),
            "Region acquisition queries the actual map and region together");
        foreach (var pair in new[] { ("CanGetItemsCondition", "ClassIds"), ("CanFightMonsterCondition", "MonsterIds") }) {
            calls.Clear();
            var row = new JObject { ["_type"] = pair.Item1, [pair.Item2] = new JArray(1, 2, 3) };
            Require(!conditions.IsMet(row) && calls.SequenceEqual(new[] { 1, 2 }),
                "Source/monster acquisition preserves original all-members short circuit");
        }
        var copy = JObject.Parse(Fixture().ToString());
        copy["conditions"] = new JArray(
            new JObject { ["ClassId"] = 1, ["Condition"] = JObject.Parse(@"{'_type':'LevelCondition','Level':99,'Op':'>='}") },
            new JObject { ["ClassId"] = 2, ["Condition"] = JObject.Parse(@"{'_type':'UnmigratedCondition'}") });
        var conditional = new OfflineHomeDelegateTaskConditions(OfflineHomeDelegateTaskData.Load(copy.ToString()), context);
        Require(!conditional.IsMet(JObject.Parse(@"{'_type':'CompositeAndCondition','Ids':[1,2]}")),
            "AND stops before an unreachable unbound condition");
        copy["conditions"][0]["Condition"]["Level"] = 1;
        conditional = new OfflineHomeDelegateTaskConditions(OfflineHomeDelegateTaskData.Load(copy.ToString()), context);
        Require(conditional.IsMet(JObject.Parse(@"{'_type':'CompositeOrCondition','Ids':[1,2]}")),
            "OR stops before an unreachable unbound condition");
        Throws<NotSupportedException>(() => conditional.IsMet(JObject.Parse(@"{'_type':'UnmigratedCondition'}")));
        var unbound = new OfflineHomeDelegateTaskConditions(fixture, new OfflineHomeDelegateTaskConditionContext());
        Throws<InvalidOperationException>(() => unbound.IsMet(JObject.Parse(@"{'_type':'LevelCondition','Level':1,'Op':'>='}")));
        context.Level = () => int.MaxValue; context.ItemCount = _ => long.MaxValue;
        context.NpcFriendshipLevel = _ => int.MaxValue; context.RegionActive = (_, __) => true;
        context.CanGetItem = _ => true; context.CanFightMonster = _ => true;
        var current = new OfflineHomeDelegateTaskConditions(actual, context);
        var highResults = actual.Tasks.Select(task => current.IsMet((JObject)task.CopyOriginalRow()["AcquestCondition"])).ToArray();
        Require(highResults.Any(value => value) && highResults.Any(value => !value),
            "High inventory and friendship still respect original reverse and upper-bound acquisition conditions");
        context.NpcFriendshipLevel = _ => 0; context.RegionActive = (_, __) => false;
        context.CanGetItem = _ => false; context.CanFightMonster = _ => false; context.ItemCount = _ => 0;
        Require(actual.Tasks.All(task => !current.IsMet((JObject)task.CopyOriginalRow()["AcquestCondition"])),
            "A player without original friendship/world/source prerequisites receives no eligible delegate");
    }
}
