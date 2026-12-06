using System;
using System.Collections.Generic;
using System.Reflection;
using UnityEngine;
using Zjcs.Official.HomeActorSchedule;
using Zjcs.Official.HomeVisitorSpots;
using Object = UnityEngine.Object;

public static class HomeVisitorSpotsValidation
{
    static int checks;
    static readonly List<string> errors = new List<string>();
    static void Need(bool value, string message) { if (!value) throw new Exception(message); checks++; }
    static void Near(float a, float b, string message) => Need(Math.Abs(a-b) < .00001f, message);
    static void Set(object target, string field, object value) => target.GetType()
        .GetField(field, BindingFlags.Instance | BindingFlags.NonPublic).SetValue(target,value);
    static void OnLog(string message, string stack, LogType type)
    { if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) errors.Add(message); }

    public static void Run()
    {
        Application.logMessageReceived += OnLog;
        try {
            CheckRandom();
            CheckRoadAndSpots();
            Need(errors.Count == 0, "Unexpected visitor-spot diagnostics: " + string.Join("; ", errors));
            Debug.Log("HOME_VISITOR_SPOTS_PASSED: " + checks + " checks; original local coordinates, road, occupation, previous-spot exclusion and quantized random range");
        } finally { Application.logMessageReceived -= OnLog; }
    }

    static void CheckRandom()
    {
        int calls = 0;
        Func<int,int,int> range = (start,end) => {
            Need(start == 0 && end == 1000000, "Float range consumes the original million-step integer interval");
            calls++; return 125000;
        };
        Near(HomeScheduleRandom.Range(0f,1f,range), .125f, "Visitor road position preserves source quantization");
        Near(HomeScheduleRandom.Range(4f,8f,range), 4.5f, "Non-unit floating interval preserves offset and scale");
        Near(HomeScheduleRandom.Range(3f,3.000001f,null), 3f, "Tiny floating interval returns its start without an RNG");
        Near(HomeScheduleRandom.Range(4f,2f,null), 4f, "Reversed floating interval retains the original early return");
        Need(calls == 2, "Degenerate floating intervals do not advance the random stream");
        bool rejected = false;
        try { HomeScheduleRandom.Range(1,1,(a,b)=>a); }
        catch (ArgumentOutOfRangeException) { rejected = true; }
        Need(rejected, "Integer empty interval retains its original exception");
    }

    static void CheckRoadAndSpots()
    {
        var parent = new GameObject("VisitorRoadParent");
        parent.transform.position = new Vector3(19,31,-2);
        var root = new GameObject("VisitorRoad"); root.SetActive(false);
        root.transform.SetParent(parent.transform,false);
        try {
            var manager = root.AddComponent<HomeVisitorSpotManager>();
            Set(manager,"mCreatePos",new Vector3(-5,2,1));
            Set(manager,"mRoadPoints",new[] { new Vector3(-4,1,0), new Vector3(0,3,2), new Vector3(4,2,4) });
            int randomCalls = 0;
            manager.RandomRange = (start,end) => { randomCalls++; Need(end > start, "Spot selection requests a nonempty original integer interval"); return start; };
            var a = new GameObject("StandA"); a.transform.SetParent(root.transform,false); a.transform.localPosition = new Vector3(2,5,1);
            var first = a.AddComponent<HomeVisitorSpotData>();
            Set(first,"mAnimParam","visitor_stand"); Set(first,"mStayTime",13f);
            Set(first,"mNeedTransition",true); Set(first,"mTransitionDuration",.7f); Set(first,"mTransitionXOffset", -.8f);
            Set(first,"mOverrideSortingOrder",true); Set(first,"mSortingOrder",17);
            var b = new GameObject("StandB"); b.transform.SetParent(root.transform,false); b.transform.localPosition = new Vector3(-1,4,2);
            var second = b.AddComponent<HomeVisitorSpotData>();
            Set(second,"mTransitionXOffset",99f);
            b.SetActive(false);
            manager.InitIfNeeded();
            Need(manager.CreatePos == new Vector3(-5,2,1), "Create position retains its authored local value");
            Near(manager.RoadDistance,8f,"Road distance uses endpoint X separation");
            Near(manager.GetRoadPercent(-8),0,"Road percent clamps before its first point");
            Near(manager.GetRoadPercent(0),.5f,"Road percent normalizes authored X");
            Near(manager.GetRoadPercent(20),1,"Road percent clamps beyond its last point");
            Need(manager.GetPosByPercent(0) == new Vector3(-4,1,0),"Road starts at its original three-axis point");
            Need(manager.GetPosByPercent(.5f) == new Vector3(0,3,2),"Road visits its authored intermediate curve key");
            Need(manager.GetRoadPosByPos(new Vector3(4,999,-900)) == new Vector3(4,2,4),"Road projection uses X and restores authored Y/Z");
            Need(first.TargetPos == a.transform.localPosition && first.TargetPos != a.transform.position,
                "Stand target uses local coordinates beneath a translated parent");
            Need(first.PosWithOffset == first.TargetPos + new Vector3(-.8f,0,0),"Transition changes only the authored local X");
            Need(second.PosWithOffset == second.TargetPos,"Disabled transition ignores its configured offset");
            Need(first.AnimParam == "visitor_stand" && first.StayTime == 13 && first.NeedTransition
                && first.TransitionDuration == .7f && first.OverrideSortingOrder && first.SortingOrder == 17,
                "Stand exposes original animation, duration, transition and sorting settings");
            Need(manager.TryOccupySpot(out var selected) && selected == first && first.IsOccupied,
                "First selection occupies the first free hierarchy entry");
            Need(manager.TryOccupySpot(out selected) && selected == second && second.IsOccupied,
                "Inactive stand remains in the original inclusive hierarchy scan");
            int before = randomCalls;
            Need(!manager.TryOccupySpot(out selected) && !selected && randomCalls == before,
                "A full road neither selects a stand nor consumes randomness");
            manager.FreeSpot(first);
            Need(!first.IsOccupied && !manager.TryOccupySpot(out selected) && !selected && randomCalls == before,
                "The last returned stand stays excluded even when it is the only free one");
            manager.FreeSpot(second);
            Need(manager.TryOccupySpot(out selected) && selected == first,"Returning another stand makes the previous one eligible");
            Set(manager,"mRoadPoints",new[] { Vector3.zero, Vector3.right * 100 });
            manager.InitIfNeeded();
            Near(manager.RoadDistance,8f,"Repeated manager initialization preserves its original once-only guard");
            manager.RandomRange = (start,end) => 500000;
            Near(manager.GetRandomPosPercent(),.5f,"Manager random road position uses the shared quantized float rule");
        } finally { Object.DestroyImmediate(parent); }
    }
}
