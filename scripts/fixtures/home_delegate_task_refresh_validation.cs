using System;
using System.IO;
using System.Linq;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.Progression;

public static class DelegateRefreshCheck
{
    static int checks;
    static void Require(bool value, string reason)
    { if (!value) throw new Exception(reason); checks++; }
    static void Throws<T>(Action action) where T : Exception
    { try { action(); } catch (T) { checks++; return; } throw new Exception("Expected " + typeof(T).Name); }

    public static int Run(OfflineHomeDelegateTaskData data)
    {
        DateTime now = new DateTime(2026, 12, 1, 6, 0, 0, DateTimeKind.Local);
        var empty = OfflineHomeDelegateTaskRefresh.Read("", data);
        int seeds = 0;
        var first = OfflineHomeDelegateTaskRefresh.Prepare(empty, data, now, OfflineRefreshClock.DayStart,
            _ => true, () => { seeds++; return 7391; });
        Require(first.Tasks.Count == 10 && seeds == 1 && first.NextTaskId == 11
            && first.Tasks.Select(task => task.TaskId).SequenceEqual(Enumerable.Range(1, 10).Select(id => (long)id)),
            "First opening generates exactly today's ten separately identified instances");
        Require(first.Tasks.All(task => task.CreateTime == now && task.TaskState == OfflineDelegateTaskState.Processing
                && !task.Pinned && task.AdditionParams.Count == 0),
            "New instances retain original initial state and no invented historical progress");
        Require(empty.Tasks.Count == 0 && empty.NextTaskId == 1 && empty.RandomState == 0
                && empty.LastRefreshBoundaryTicks == 0, "Preparing a refresh never mutates the saved source");
        string firstJson = OfflineHomeDelegateTaskRefresh.Write(first, data);
        var restored = OfflineHomeDelegateTaskRefresh.Read(firstJson, data);
        Require(OfflineHomeDelegateTaskRefresh.Write(restored, data) == firstJson,
            "Cold serialization preserves task identities, additional parameters and random state");
        Require(OfflineHomeDelegateTaskRefresh.Prepare(restored, data, now.AddHours(23), OfflineRefreshClock.DayStart,
                _ => throw new Exception("Unexpected acquisition"), () => throw new Exception("Unexpected seed")) == null,
            "Opening again within a refresh day consumes no draw and does not replace tasks");
        Require(OfflineHomeDelegateTaskRefresh.Prepare(restored, data, now.AddDays(-1), OfflineRefreshClock.DayStart,
                _ => throw new Exception("Unexpected acquisition"), null) == null,
            "Clock rollback cannot regenerate an older day");
        restored.Daily.CompletedCount = 2; restored.Daily.ExtraCount = 5;
        restored.TotalNpcFinishCounts[10501] = 7;
        restored.Tasks[0].TaskState = OfflineDelegateTaskState.Received;
        restored.Tasks[1].AdditionParams["Int64"] = "23";
        string before = OfflineHomeDelegateTaskRefresh.Write(restored, data);
        var next = OfflineHomeDelegateTaskRefresh.Prepare(restored, data, now.AddDays(3), OfflineRefreshClock.DayStart, _ => true, null);
        Require(next.Tasks.Count == 10 && next.Tasks.Min(task => task.TaskId) == 11 && next.Tasks.Max(task => task.TaskId) == 20
            && !next.Tasks.Any(task => restored.Tasks.Any(old => old.TaskId == task.TaskId)),
            "Crossing multiple days replaces old tasks with today's ten and does not backfill missed days");
        Require(next.Tasks.All(task => task.TaskState == OfflineDelegateTaskState.Processing && task.AdditionParams.Count == 0)
            && next.Daily.CompletedCount == 0 && next.Daily.ExtraCount == 3 && next.TotalNpcFinishCounts[10501] == 7,
            "Daily replacement preserves lifetime NPC totals and carries only unused extra quota");
        Require(OfflineHomeDelegateTaskRefresh.Write(restored, data) == before,
            "Replacement cannot change old instances or counters before persistence succeeds");
        var replay = OfflineHomeDelegateTaskRefresh.Prepare(OfflineHomeDelegateTaskRefresh.Read(before, data), data,
            now.AddDays(3), OfflineRefreshClock.DayStart, _ => true, null);
        Require(OfflineHomeDelegateTaskRefresh.Write(next, data) == OfflineHomeDelegateTaskRefresh.Write(replay, data),
            "Reloading an uncommitted source repeats the exact task draw and random advance");
        Throws<InvalidOperationException>(() => OfflineHomeDelegateTaskRefresh.Prepare(restored, data,
            now.AddDays(1), OfflineRefreshClock.DayStart, _ => false, null));
        Throws<NotSupportedException>(() => OfflineHomeDelegateTaskRefresh.Prepare(restored, data,
            now.AddDays(1), OfflineRefreshClock.DayStart, _ => throw new NotSupportedException("Unbound source"), null));
        Require(OfflineHomeDelegateTaskRefresh.Write(restored, data) == before,
            "Empty acquisition and owner failure preserve all saved tasks, counters and randomness");
        var overflow = OfflineHomeDelegateTaskRefresh.Read(before, data); overflow.NextTaskId = long.MaxValue;
        Throws<OverflowException>(() => OfflineHomeDelegateTaskRefresh.Prepare(overflow, data,
            now.AddDays(1), OfflineRefreshClock.DayStart, _ => true, null));
        Require(overflow.NextTaskId == long.MaxValue && overflow.Tasks.Count == 10,
            "Identity exhaustion cannot partially replace the old ledger");
        var beforeSix = OfflineHomeDelegateTaskRefresh.Prepare(empty, data, now.AddSeconds(-1), OfflineRefreshClock.DayStart, _ => true, () => 1);
        Require(beforeSix.LastRefreshBoundaryTicks == now.AddDays(-1).Ticks
            && OfflineHomeDelegateTaskRefresh.Prepare(beforeSix, data, now, OfflineRefreshClock.DayStart, _ => true, null) != null,
            "The real shared 06:00 boundary refreshes exactly at the selected local reset time");
        var invalid = JObject.Parse(firstJson); invalid["Version"] = 2;
        Throws<InvalidDataException>(() => OfflineHomeDelegateTaskRefresh.Read(invalid.ToString(), data));
        invalid = JObject.Parse(firstJson); invalid["Tasks"][1]["TaskId"] = invalid["Tasks"][0]["TaskId"].DeepClone();
        Throws<InvalidDataException>(() => OfflineHomeDelegateTaskRefresh.Read(invalid.ToString(), data));
        invalid = JObject.Parse(firstJson); invalid["Tasks"][0]["TaskClassId"] = -1;
        Throws<InvalidDataException>(() => OfflineHomeDelegateTaskRefresh.Read(invalid.ToString(), data));
        invalid = JObject.Parse(firstJson); invalid.Remove("RandomState");
        Throws<JsonSerializationException>(() => OfflineHomeDelegateTaskRefresh.Read(invalid.ToString(), data));
        Throws<JsonReaderException>(() => OfflineHomeDelegateTaskRefresh.Read("{\"Version\":1,\"Version\":2}", data));
        long left = 89123, right = left;
        Require(Enumerable.Range(0, 512).All(_ => OfflineTransactionRandom.Next(ref left, long.MaxValue)
            == OfflineTransactionRandom.Next(ref right, long.MaxValue)) && left == right,
            "The shared transaction random stream replays through large exclusive bounds");
        long zero = 0; Throws<ArgumentException>(() => OfflineTransactionRandom.Next(ref zero, 1));
        long originalRandom = left; Throws<ArgumentOutOfRangeException>(() => OfflineTransactionRandom.Next(ref left, 0));
        Require(left == originalRandom && OfflineTransactionRandom.Next(ref left, 1) == 0,
            "Invalid bounds cannot advance randomness and a unit bound returns its sole member");
        return checks;
    }
}
