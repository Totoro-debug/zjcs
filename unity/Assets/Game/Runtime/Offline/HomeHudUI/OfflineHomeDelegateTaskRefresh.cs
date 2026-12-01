using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using Zjcs.Offline.Progression;

namespace Zjcs.Offline.HomeHudUI
{
    // Numeric values follow Common.TaskState in the fixed official source.
    public enum OfflineDelegateTaskState { Processing, Completed, Received, Expired, Removed, Failed }

    public static class OfflineHomeDelegateTaskRefresh
    {
        public sealed class Instance
        {
            [JsonProperty(Required = Required.Always)] public long TaskId;
            [JsonProperty(Required = Required.Always)] public int TaskClassId;
            [JsonProperty(Required = Required.Always)] public OfflineDelegateTaskState TaskState;
            [JsonProperty(Required = Required.Always)] public bool Pinned;
            [JsonProperty(Required = Required.Always)] public DateTime CreateTime;
            [JsonProperty(Required = Required.Always)] public Dictionary<string, string> AdditionParams = new Dictionary<string, string>();
        }

        public sealed class State
        {
            [JsonProperty(Required = Required.Always)] public int Version = 1;
            [JsonProperty(Required = Required.Always)] public long LastRefreshBoundaryTicks;
            [JsonProperty(Required = Required.Always)] public long NextTaskId = 1;
            [JsonProperty(Required = Required.Always)] public long RandomState;
            [JsonProperty(Required = Required.Always)] public List<Instance> Tasks = new List<Instance>();
            [JsonProperty(Required = Required.Always)] public OfflineHomeDelegateTaskDailyRecord.State Daily = new OfflineHomeDelegateTaskDailyRecord.State();
            [JsonProperty(Required = Required.Always)] public Dictionary<int, int> TotalNpcFinishCounts = new Dictionary<int, int>();
        }

        public static State Read(string json, OfflineHomeDelegateTaskData data)
        {
            if (data == null) throw new ArgumentNullException(nameof(data));
            if (json == null) throw new ArgumentNullException(nameof(json));
            if (json.Length == 0) return new State();
            if (json.Length > 2_000_000) throw new InvalidDataException("The delegate ledger exceeds the save limit.");
            var root = JObject.Parse(json, new JsonLoadSettings { DuplicatePropertyNameHandling = DuplicatePropertyNameHandling.Error });
            var state = root.ToObject<State>();
            Validate(state, data);
            return state;
        }

        public static string Write(State state, OfflineHomeDelegateTaskData data)
        {
            Validate(state, data);
            string json = JsonConvert.SerializeObject(state);
            if (json.Length > 2_000_000) throw new InvalidDataException("The delegate ledger exceeds the save limit.");
            return json;
        }

        // Returns a detached candidate, or null for a current/newer checkpoint.
        // Only the save transaction may publish this candidate.
        public static State Prepare(State saved, OfflineHomeDelegateTaskData data, DateTime localNow,
            Func<DateTime, DateTime> dayStart, Func<JObject, bool> acquisitionMet, Func<long> initialSeed)
        {
            Validate(saved, data);
            if (dayStart == null) throw new ArgumentNullException(nameof(dayStart));
            if (acquisitionMet == null) throw new ArgumentNullException(nameof(acquisitionMet));
            DateTime boundary = dayStart(localNow);
            if (boundary.Ticks <= 0 || boundary > localNow)
                throw new ArgumentException("The shared refresh boundary must precede the current time.");
            if (boundary.Ticks <= saved.LastRefreshBoundaryTicks) return null;
            var next = Read(Write(saved, data), data);
            if (next.RandomState == 0) {
                if (initialSeed == null) throw new ArgumentNullException(nameof(initialSeed));
                next.RandomState = initialSeed();
                if (next.RandomState == 0) throw new ArgumentException("A nonzero initial random seed is required.");
            }
            next.Tasks.Clear();
            for (int i = 0; i < data.RefreshCount; i++) {
                var task = data.Draw(acquisitionMet, bound => OfflineTransactionRandom.Next(ref next.RandomState, bound));
                if (task == null) throw new InvalidOperationException("No delegate satisfies the player's original acquisition conditions.");
                long taskId = next.NextTaskId;
                next.NextTaskId = checked(taskId + 1);
                next.Tasks.Add(new Instance {
                    TaskId = taskId, TaskClassId = task.ClassId,
                    TaskState = OfflineDelegateTaskState.Processing, CreateTime = localNow
                });
            }
            next.Daily = OfflineHomeDelegateTaskDailyRecord.Update(next.Daily, localNow,
                (left, right) => left != default && dayStart(left).Ticks == dayStart(right).Ticks);
            next.LastRefreshBoundaryTicks = boundary.Ticks;
            Validate(next, data);
            return next;
        }

        static void Validate(State state, OfflineHomeDelegateTaskData data)
        {
            if (state == null || data == null || state.Version != 1 || state.NextTaskId <= 0
                || state.LastRefreshBoundaryTicks < 0 || state.LastRefreshBoundaryTicks > DateTime.MaxValue.Ticks
                || state.Tasks == null || state.Tasks.Count > data.MaximumCount || state.Daily == null
                || state.Daily.CompletedCount < 0 || state.Daily.ExtraCount < 0 || state.TotalNpcFinishCounts == null
                || state.TotalNpcFinishCounts.Count > 10000 || state.TotalNpcFinishCounts.Any(pair => pair.Key <= 0 || pair.Value < 0))
                throw new InvalidDataException("The delegate ledger is invalid or unsupported.");
            var identities = new HashSet<long>();
            foreach (var task in state.Tasks) {
                if (task == null || task.TaskId <= 0 || task.TaskId >= state.NextTaskId || !identities.Add(task.TaskId)
                    || !Enum.IsDefined(typeof(OfflineDelegateTaskState), task.TaskState) || task.CreateTime == default
                    || task.AdditionParams == null || task.AdditionParams.Count > 100
                    || task.AdditionParams.Any(pair => string.IsNullOrEmpty(pair.Key) || pair.Key.Length > 128
                        || pair.Value == null || pair.Value.Length > 10000))
                    throw new InvalidDataException("A delegate instance is invalid.");
                try { data.Task(task.TaskClassId); }
                catch (KeyNotFoundException error) { throw new InvalidDataException("A delegate instance has no original definition.", error); }
            }
            if (state.LastRefreshBoundaryTicks == 0 && (state.Tasks.Count != 0 || state.RandomState != 0
                || state.Daily.CompletedCount != 0 || state.Daily.ExtraCount != 0 || state.Daily.LastUpdate != default))
                throw new InvalidDataException("An uninitialized delegate ledger contains generated state.");
            if (state.LastRefreshBoundaryTicks != 0 && (state.RandomState == 0 || state.Daily.LastUpdate.Ticks < state.LastRefreshBoundaryTicks))
                throw new InvalidDataException("A generated delegate ledger has no persisted random state.");
        }
    }
}
