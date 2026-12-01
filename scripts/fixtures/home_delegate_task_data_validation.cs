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
        ["texts"] = new JArray(new[] { 10, 11, 12, 20 }.SelectMany(id => new[] { "title", "progress" }
            .Select(suffix => new JObject { ["key"] = $"task_{id}_{suffix}", ["text"] = "Original " + suffix }))),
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
        Console.WriteLine("HOME_DELEGATE_TASK_DATA_RUNTIME_PASSED " + checks);
        return 0;
    }
}
