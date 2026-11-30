using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEngine;

namespace Zjcs.Presentation.Home
{
    /// <summary>Runs the original forced Home action graphs against a shared actor view.</summary>
    public sealed class HomeForcedStoryActionPlayer
    {
        public sealed class TimedSelection
        {
            public string BehaviourId;
            public int Duration;
        }
        private readonly JObject source;
        private readonly Action<JObject> execute;
        private readonly Func<TimedSelection> selectTimedBehaviour;
        private readonly List<JObject> commands = new List<JObject>();
        private int index;
        private float runtimeTime, waitStart;
        private int plannedDuration;
        private bool waiting;
        private bool forceFinishing;
        private string behaviour;

        public bool IsRunning => index < commands.Count;
        public Exception Failure { get; private set; }

        public HomeForcedStoryActionPlayer(JObject source, Action<JObject> execute,
            Func<TimedSelection> selectTimedBehaviour = null)
        {
            this.source = source ?? throw new ArgumentNullException(nameof(source));
            this.execute = execute ?? throw new ArgumentNullException(nameof(execute));
            this.selectTimedBehaviour = selectTimedBehaviour;
        }

        public static JObject LoadSource(string resource = "Home/forced-story-actions")
        {
            TextAsset asset = Resources.Load<TextAsset>(resource);
            if (!asset) throw new InvalidDataException("Original Home forced action bindings are unavailable.");
            return JObject.Parse(asset.text);
        }

        public static JObject LoadSources(params string[] resources)
        {
            if (resources == null || resources.Length == 0) throw new ArgumentException("Bind at least one original actor catalog.");
            var result = LoadSource(resources[0]);
            foreach (string resource in resources.Skip(1)) {
                var additional = LoadSource(resource);
                foreach (var section in additional.Properties()) {
                    if (section.Name == "behaviours") {
                        foreach (var actor in ((JObject)section.Value).Properties()) {
                            var target = result["behaviours"][actor.Name] as JObject;
                            if (target == null) result["behaviours"][actor.Name] = target = new JObject();
                            AddUnique(target, (JObject)actor.Value, "behaviours/" + actor.Name);
                        }
                    } else if (section.Value is JObject dictionary) {
                        var target = result[section.Name] as JObject;
                        if (target == null) result[section.Name] = target = new JObject();
                        AddUnique(target, dictionary, section.Name);
                    } else if (result[section.Name] == null) result[section.Name] = section.Value.DeepClone();
                    else if (!JToken.DeepEquals(result[section.Name], section.Value))
                        throw new InvalidDataException("Conflicting original actor catalog value: " + section.Name);
                }
            }
            return result;
        }

        private static void AddUnique(JObject target, JObject additional, string scope)
        {
            foreach (var entry in additional.Properties()) {
                if (target[entry.Name] == null) target[entry.Name] = entry.Value.DeepClone();
                else if (!JToken.DeepEquals(target[entry.Name], entry.Value))
                    throw new InvalidDataException("Conflicting original actor record: " + scope + "/" + entry.Name);
            }
        }

        public void Force(string actorKind, string behaviourId)
        {
            JObject binding = source["behaviours"]?[actorKind]?[behaviourId] as JObject;
            if (binding == null) throw new NotSupportedException("Original Home behaviour is not recovered: " + actorKind + "/" + behaviourId);
            JObject nodes = source["graphs"]?[(string)binding["graphGuid"]]?["nodes"] as JObject
                ?? throw new InvalidDataException("Original Home action graph is missing.");
            JObject root = nodes.Properties().Select(value => (JObject)value.Value)
                .Single(value => (string)value["_type"] == "ActionRootNode");
            var next = new List<JObject>();
            Flatten(nodes, root, next, new HashSet<int>());
            JObject range = (JObject)binding["definition"]["DefaultDurationRange"];
            int minimum = (int)range["x"], maximum = (int)range["y"];
            plannedDuration = minimum == maximum ? minimum : UnityEngine.Random.Range(minimum, maximum);
            commands.Clear();
            commands.AddRange(next);
            behaviour = behaviourId;
            index = 0;
            waiting = false;
            forceFinishing = false;
            Failure = null;
            // A story action requests the behaviour and immediately continues its story graph.
            Tick(0f);
        }

        public void ForceFinish(string behaviourId)
        {
            // HomeBehaviourGraphOrchestrator only marks the running matching
            // action; its sustain wait consumes the flag on the next graph tick.
            if (IsRunning && string.Equals(behaviour, behaviourId, StringComparison.Ordinal))
                forceFinishing = true;
        }

        private static void Flatten(JObject nodes, JObject node, List<JObject> result, HashSet<int> parents)
        {
            int id = (int)node["NodeId"];
            if (!parents.Add(id)) throw new InvalidDataException("Original Home action graph contains a cycle.");
            string type = (string)node["_type"];
            if (type == "ActionRootNode" || type == "ActionSequenceNode")
            {
                JObject ports = (JObject)node["ports"];
                IEnumerable<JProperty> outputs = type == "ActionRootNode"
                    ? ports.Properties().Where(value => value.Name == "Output")
                    : ports.Properties().Where(value => value.Name == "Children")
                        .Concat(ports.Properties().Where(value => value.Name.StartsWith("Children ", StringComparison.Ordinal))
                            .OrderBy(value => int.Parse(value.Name.Substring("Children ".Length), System.Globalization.CultureInfo.InvariantCulture)));
                int count = 0;
                foreach (JProperty port in outputs)
                    foreach (JObject link in port.Value["connections"])
                    {
                        JObject child = nodes[(string)link["node"]] as JObject
                            ?? throw new InvalidDataException("Original Home action port targets a missing node.");
                        Flatten(nodes, child, result, parents);
                        count++;
                        if (type == "ActionRootNode") break; // Original root executes its first connection.
                    }
                if (type == "ActionRootNode" && count == 0) throw new InvalidDataException("Original Home action root has no successor.");
            }
            else result.Add(node);
            parents.Remove(id);
        }

        public void Tick(float unscaledDeltaTime)
        {
            if (unscaledDeltaTime < 0 || float.IsNaN(unscaledDeltaTime) || float.IsInfinity(unscaledDeltaTime))
                throw new ArgumentOutOfRangeException(nameof(unscaledDeltaTime));
            try { TickCore(unscaledDeltaTime); }
            catch (Exception error)
            {
                Failure = error;
                index = commands.Count;
                throw;
            }
        }

        private void TickCore(float unscaledDeltaTime)
        {
            float scale = (float)source["homeTimeScale"];
            runtimeTime += unscaledDeltaTime * scale;
            while (index < commands.Count)
            {
                JObject command = commands[index];
                string type = (string)command["_type"];
                if (type == "ActionWaitNode" || type == "ActionWaitAndKeepNode" || type == "ActionWaitPlannedDurationNode")
                {
                    if (type != "ActionWaitNode" && forceFinishing) {
                        waiting = false;
                        index++;
                        continue;
                    }
                    if (!waiting)
                    {
                        waiting = true;
                        waitStart = runtimeTime;
                        return; // Original wait nodes enter Running even for a zero duration.
                    }
                    float duration = type == "ActionWaitNode"
                        ? Mathf.Max(0f, (float)command["DurationSeconds"] * scale) : Mathf.Max(0, plannedDuration);
                    if (runtimeTime - waitStart < duration) return;
                    if (type == "ActionWaitAndKeepNode")
                    {
                        if (selectTimedBehaviour == null)
                            throw new NotSupportedException("The shared Home timed-behaviour selector is required after " + behaviour + ".");
                        TimedSelection renewed = selectTimedBehaviour();
                        if (renewed != null && renewed.BehaviourId == behaviour)
                        {
                            plannedDuration = Math.Max(0, renewed.Duration);
                            waitStart = runtimeTime;
                            return;
                        }
                        if (renewed == null && (int?)command["ExitWhenPreviewFailed"] != 1) return;
                    }
                    waiting = false;
                }
                else execute(command);
                index++;
            }
        }
    }
}
