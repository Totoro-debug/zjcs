using System;
using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Official.HomeActorSchedule;
using Zjcs.Official.HomeEnvironmentTime;
using Zjcs.Official.HomeUI;
using Zjcs.Official.HomeEntityBindings;

public static class HomeActorScheduleValidation
{
    static int checks;
    static void Require(bool condition, string text) { if (!condition) throw new Exception(text); Debug.Log("SCHEDULE_CHECK " + (++checks) + ": " + text); }
    static HomeDayTime At(int hour, int minute = 0) => new HomeDayTime { Hour = hour, Minute = minute };
    public static void Run()
    {
        var real = ScriptableObject.CreateInstance<HomeActionBehaviourCatalog>();
        var catalog = ScriptableObject.CreateInstance<HomeActionBehaviourCatalog>();
        try {
            var asset = Resources.Load<TextAsset>("Home/ActorSchedule/player-catalog");
            Require(asset, "Current official player catalog is installed");
            JsonUtility.FromJsonOverwrite(asset.text, real);
            Require(real.Definitions.Count == 22 && real.TimedSegments.Count == 14 && real.DefinitionMap["Sleep"].RequiredFurniture == EFurniture.Bed,
                "Actual current catalog retains 22 definitions, 14 segments and the bed prerequisite");
            Require(real.TimedSegments[0].FrequencyLimits.Single().IsOpposite && real.TimedSegments[0].FrequencyLimits[0].BehaviourId == "Sleep",
                "Original opposite-frequency Boolean survives actual Unity JSON deserialization");
            var points = new Points(); var data = new Data();
            int calls = 0, max = 0;
            Func<int, int, int> range = (low, high) => { Require(low == 0, "Weighted random lower bound is inclusive zero"); calls++; max = high; return low; };
            Require(HomeTimedBehaviourSelector.TrySelect(real, At(0), data, points, range, out var result) && result.Definition.BehaviourId == "Sleep" && max == 169 && calls == 1,
                "Actual midnight schedule selects from all original candidates with exact total weight");
            Require(points.Calls.Count == 16 && points.Calls[0] == "plain:Sleep" && points.Calls[15] == "plain:TreeGift",
                "Full point selection queries execute once per valid candidate in original order");
            Require(!real.TimedSegments[0].Contains(At(7)) && real.TimedSegments[1].Contains(At(7)) && !real.TimedSegments[13].Contains(At(24)),
                "Real schedule boundaries retain inclusive starts and exclusive ends");
            var wrap = new HomeTimedBehaviourSegment { BeginTime = At(22), EndTime = At(6) };
            Require(wrap.Contains(At(23)) && wrap.Contains(At(5, 59)) && !wrap.Contains(At(6)) && !wrap.Contains(At(12)), "Cross-midnight intervals preserve both branches");
            wrap.EndTime = wrap.BeginTime;
            Require(wrap.Contains(At(12)), "Equal begin/end retains the official all-day rule");
            var first = new HomeActionBehaviourDefinition { BehaviourId = "First", RequiredFurniture = EFurniture.None, DefaultDurationRange = new Vector2Int(4, 9) };
            var second = new HomeActionBehaviourDefinition { BehaviourId = "Second", RequiredFurniture = EFurniture.Bed };
            catalog.Definitions.AddRange(new[] { first, second, new HomeActionBehaviourDefinition { BehaviourId = "First", RequiredFurniture = EFurniture.Desk } });
            Require(ReferenceEquals(catalog.DefinitionMap["First"], first) && !catalog.DefinitionMap.ContainsKey("first"), "Definition cache keeps the first duplicate and ordinal case-sensitive keys");
            var segment = new HomeTimedBehaviourSegment { BeginTime = At(0), EndTime = At(0), SegmentId = "test" };
            segment.WeightedBehaviours.AddRange(new[] { new HomeWeightedBehaviourReference { BehaviourId="Missing", Weight=999 },
                new HomeWeightedBehaviourReference { BehaviourId="First", Weight=0 }, new HomeWeightedBehaviourReference { BehaviourId="First", Weight=2 },
                new HomeWeightedBehaviourReference { BehaviourId="Second", Weight=3 } });
            catalog.TimedSegments.Add(segment);
            points.Calls.Clear(); data.HasBed = false; calls = 0;
            Require(HomeTimedBehaviourSelector.TrySelect(catalog, At(12), data, points, range, out result) && result.Definition == first && max == 2 && calls == 1
                && points.Calls.SequenceEqual(new[] { "plain:First" }), "Missing/zero-weight/furniture-blocked candidates are rejected before point queries and random selection");
            data.HasBed = true; points.Calls.Clear();
            var actor = new object(); var frequency = new HomeActorBehaviourFrequencyData();
            var context = new HomeTimedBehaviourSelectionContext(data, points, frequency, 3, true, (low, high) => high - 1, actor);
            Require(HomeTimedBehaviourSelector.TrySelect(catalog, At(12), context, out result) && result.Definition == second
                && points.Calls.SequenceEqual(new[] { "reachable:First", "reachable:Second" }) && ReferenceEquals(points.Actor, actor),
                "Actor contexts execute original reachable-point queries and the upper random boundary selects the final candidate");
            points.Block = "Second";
            Require(HomeTimedBehaviourSelector.TrySelect(catalog, At(12), context, out result) && result.Definition == first,
                "A failed reachability query excludes only that candidate");
            points.Block = null;
            segment.FrequencyLimits.Add(new HomeBehaviourFrequencyLimit { BehaviourId="Second", Count=1 });
            frequency.AddRecord(3, "test", "Second");
            Require(HomeTimedBehaviourSelector.TrySelect(catalog, At(12), context, out result) && result.Definition == first,
                "Frequency is checked after availability and rejects a candidate exactly at its daily segment limit");
            var disabled = new HomeTimedBehaviourSelectionContext(data, points, frequency, 3, false, (low, high) => high - 1, actor);
            Require(HomeTimedBehaviourSelector.TrySelect(catalog, At(12), disabled, out result) && result.Definition == second, "Disabled natural-time frequency gating preserves the original candidate");
            segment.FrequencyLimits.Clear(); segment.FrequencyLimits.Add(new HomeBehaviourFrequencyLimit { BehaviourId="First", IsOpposite=true, Count=1 });
            Require(!HomeBehaviourFrequencyLimiter.CanSelect(segment, "test", "Second", frequency, 3, true)
                && HomeBehaviourFrequencyLimiter.CanSelect(segment, "test", "First", frequency, 3, true), "Opposite limits count all behaviours except the named exemption");
            Require(frequency.GetCount(4, "test", "Second") == 0 && frequency.RecordDict.Count == 0, "Changing the day clears prior frequency records");
            Require(HomeBehaviourFrequencyLimiter.BuildSegmentKey(new HomeTimedBehaviourSegment(), -2) == "segment_index_0"
                && HomeBehaviourFrequencyLimiter.BuildSegmentKey(segment, 5) == "test", "Segment keys preserve authored names and clamped-index fallback");
            Require(HomeBehaviourFrequencyLimiter.ShouldEnableFrequencyLimit(false, true)
                && HomeBehaviourFrequencyLimiter.ShouldEnableFrequencyLimit(true, null)
                && HomeBehaviourFrequencyLimiter.ShouldEnableFrequencyLimit(true, false)
                && !HomeBehaviourFrequencyLimiter.ShouldEnableFrequencyLimit(true, true), "Original play-mode/player/function-limit branches remain distinct");
            int durationCalls = 0;
            Require(first.GetRandomDuration((low, high) => { durationCalls++; Require(low == 4 && high == 9, "Duration uses the original exclusive random interval"); return high - 1; }) == 8 && durationCalls == 1,
                "Duration uses one exact random request");
            first.DefaultDurationRange = new Vector2Int(7, 7);
            Require(first.GetRandomDuration(null) == 7, "Equal duration endpoints do not request randomness");
            Require(real.Definitions.All(value => !value.TryGetDirectActionGraphProxy(out var proxy) && proxy != null && !proxy.IsValid),
                "Current catalog retains empty direct graph proxies; actual room/furniture point bindings must resolve the action graph");
            first.DirectActionGraphProxy = JsonUtility.FromJson<AssetGuidProxy<ScriptableObject>>("{\"mAssetGuid\":\"0123456789abcdef0123456789abcdef\"}");
            Require(first.TryGetDirectActionGraphProxy(out var direct) && direct.AssetGuid == "0123456789abcdef0123456789abcdef",
                "Nonempty original graph GUID proxies retain their serialized identity and positive branch");
            first.DirectActionGraphProxy = null;
            Require(!first.TryGetDirectActionGraphProxy(out _), "Absent direct proxies retain the original null branch");
            segment.WeightedBehaviours.Clear();
            catalog.TimedSegments.Add(new HomeTimedBehaviourSegment { BeginTime=At(0), EndTime=At(0), WeightedBehaviours=new List<HomeWeightedBehaviourReference> {
                new HomeWeightedBehaviourReference { BehaviourId="First", Weight=1 } } });
            Require(!HomeTimedBehaviourSelector.TrySelect(catalog, At(12), data, points, range, out _),
                "An empty first matching segment does not fall through to overlapping later segments");
            Debug.Log("HOME_ACTOR_SCHEDULE_PASSED: " + checks + " checks; exact current timed selection/frequency rules and real catalog. Graph/actor/city integration remains pending.");
        } finally { UnityEngine.Object.DestroyImmediate(real); UnityEngine.Object.DestroyImmediate(catalog); }
    }
    sealed class Data : IHomeData, IHomeScheduleFurnitureAvailability
    {
        public bool HasBed = true;
        public IHomeScheduleFurnitureAvailability PlayerData => this;
        public bool HasFurniture(EFurniture type) => type != EFurniture.Bed || HasBed;
    }
    sealed class Points : IHomeSchedulePointSelection
    {
        public readonly List<string> Calls = new List<string>(); public object Actor; public string Block;
        public bool SelectUnitPoint(string id) { Calls.Add("plain:" + id); return id != Block; }
        public bool SelectReachableUnitPoint(string id, object actor) { Actor = actor; Calls.Add("reachable:" + id); return id != Block; }
    }
}
