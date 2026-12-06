using System;
using System.Collections.Generic;
using System.Reflection;
using UnityEngine;
using Zjcs.Official.HomeVisitorMotion;
using Zjcs.Official.HomeVisitorSpots;
using Object = UnityEngine.Object;

public static class HomeVisitorMotionValidation
{
    static int checks;
    static readonly List<string> errors = new List<string>();
    static void Need(bool value, string message) { if (!value) throw new Exception(message); checks++; }
    static void Near(float a, float b, string message) => Need(Math.Abs(a-b) < .00001f, message);
    static void Set(object target, string field, object value) => target.GetType()
        .GetField(field, BindingFlags.Instance | BindingFlags.NonPublic).SetValue(target,value);
    static void OnLog(string message, string stack, LogType type)
    { if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) errors.Add(message); }

    // A rule-test view only. Production motion never creates this fixture or substitutes visuals.
    sealed class View : IHomeVisitorMotionView
    {
        public float MoveSpeed => 2f;
        public Vector3 Pos { get; private set; }
        public float AppearDuration => 1f;
        public float DisappearDuration => .5f;
        public readonly List<string> Calls = new List<string>();
        public Action Loaded;
        public int Order;
        public Vector3 Facing;
        public void CallWhenLoadComplete(Action callback) { Loaded = callback; }
        public void SetPos(Vector3 pos) { Pos = pos; Calls.Add("pos"); }
        public void LookAt(Vector3 pos) { Facing = pos; Calls.Add("look"); }
        public void SetSortingOrder(int order) { Order = order; Calls.Add("order"); }
        public void ResetSortingOrder() { Order = 0; Calls.Add("reset"); }
        public void SetAnimTrigger(string trigger) { Calls.Add("trigger:"+trigger); }
        public void SetWalkAnim() { Calls.Add("walk"); }
        public void SetIdleAnim() { Calls.Add("idle"); }
        public void PlayAppearEffect() { Calls.Add("appear"); }
        public void PlayDisappearEffect() { Calls.Add("disappear"); }
    }

    sealed class Road : IDisposable
    {
        public readonly GameObject Root;
        public readonly HomeVisitorSpotManager Manager;
        public readonly HomeVisitorSpotData Spot;
        public Road(bool transition, bool withSpot = true)
        {
            Root = new GameObject("VisitorMotionRuleRoad"); Root.SetActive(false);
            Manager = Root.AddComponent<HomeVisitorSpotManager>();
            Set(Manager,"mCreatePos",Vector3.zero);
            Set(Manager,"mRoadPoints",new[] { Vector3.zero, new Vector3(10,0,0) });
            Manager.RandomRange = (a,b) => b == 1000000 ? 700000 : a;
            if (withSpot) {
                var point = new GameObject("Stand"); point.transform.SetParent(Root.transform,false);
                point.transform.localPosition = new Vector3(6,2,0);
                Spot = point.AddComponent<HomeVisitorSpotData>();
                Set(Spot,"mNeedTransition",transition); Set(Spot,"mTransitionXOffset",-1f);
                Set(Spot,"mTransitionDuration",.5f); Set(Spot,"mStayTime",1.5f);
                Set(Spot,"mAnimParam","sit"); Set(Spot,"mOverrideSortingOrder",true); Set(Spot,"mSortingOrder",9);
            }
            Manager.InitIfNeeded();
        }
        public void Dispose() { Object.DestroyImmediate(Root); }
    }

    static void State(HomeVisitorController c, HomeVisitorState state, string message) => Need(c.GetCurrentState() == state,message);

    public static void Run()
    {
        Application.logMessageReceived += OnLog;
        try {
            CheckTransitions(); CheckImmediateAndClear(); CheckNoTransition(); CheckFreeMove();
            Need(errors.Count == 0,"Unexpected visitor-motion diagnostics: "+string.Join("; ",errors));
            Debug.Log("HOME_VISITOR_MOTION_PASSED: "+checks+" checks; original deferred load, states, movement, spot transitions, animations, sorting and pool cleanup");
        } finally { Application.logMessageReceived -= OnLog; }
    }

    static void CheckTransitions()
    {
        using (var road = new Road(true)) {
            var c = new HomeVisitorController(); var v = new View();
            c.Init(v,road.Manager,false,x => { State(x,HomeVisitorState.None,"Host initialization precedes the first state"); x.SetCreatePos(); });
            State(c,HomeVisitorState.None,"Visitor waits for asynchronous native-view loading");
            Need(v.Calls.Count == 0,"No movement or animation starts before view loading");
            v.Loaded();
            State(c,HomeVisitorState.TeleportAppear,"Loaded visitor enters teleport appearance");
            Need(string.Join(",",v.Calls) == "pos,appear","Create position precedes original appearance effect");
            c.ChangeState(HomeVisitorState.TeleportAppear);
            Need(v.Calls.Count == 2,"Repeated state assignment does not restart effects");
            c.Update(.75f); State(c,HomeVisitorState.TeleportAppear,"Appearance waits for its configured duration");
            c.Update(.25f); State(c,HomeVisitorState.ThinkMove,"Appearance completion changes state without updating its successor");
            c.Update(0f); State(c,HomeVisitorState.GoToSpot,"Think occupies a stand before walking");
            Need(c.SpotData == road.Spot && road.Spot.IsOccupied,"Visitor owns the selected stand");
            Need(v.Facing == new Vector3(6,2,0) && v.Calls[v.Calls.Count-1] == "walk","Walking faces the stand target");
            c.Update(2f); Near(v.Pos.x,4f,"Road movement uses original speed and delta time");
            c.Update(1f); State(c,HomeVisitorState.EnterSpot,"Walking clamps to the transition road point");
            Need(v.Pos == new Vector3(5,0,0) && v.Order == 9,"Transition entry applies original road offset and sorting override");
            Near(c.GetTime(),0f,"Transition resets its own clock");
            c.Update(.25f); Need(v.Pos == new Vector3(5.5f,1,0),"Entry interpolates from the road to the authored local stand");
            c.Update(.25f); State(c,HomeVisitorState.Wait,"Entry completes at the exact original duration");
            Need(v.Pos == road.Spot.TargetPos && v.Calls[v.Calls.Count-2] == "idle" && v.Calls[v.Calls.Count-1] == "trigger:sit",
                "Stand entry sets exact target, idle animation, then authored trigger");
            Near(c.GetTime(),0f,"Wait starts a fresh clock");
            c.Update(1f); State(c,HomeVisitorState.Wait,"Visitor retains its occupied stand during the stay interval");
            c.Update(.5f); State(c,HomeVisitorState.ExitSpot,"Stay duration enters the exit transition");
            Need(v.Facing == new Vector3(5,0,0),"Exit faces the projected road point");
            c.Update(.25f); Need(v.Pos == new Vector3(5.5f,1,0),"Exit interpolates back along the authored transition");
            c.Update(.25f); State(c,HomeVisitorState.ThinkMove,"Exit returns to thinking");
            Need(!road.Spot.IsOccupied && c.SpotData == null && v.Order == 0,"Exit restores sorting before releasing its stand");
            Need(c.GetPreviousState() == HomeVisitorState.ExitSpot,"Original previous-state bookkeeping survives chained callbacks");
            c.Update(0f); State(c,HomeVisitorState.FreeMove,"Last returned sole stand stays excluded");
            Near(c.GetTargetPosPercent(),.7f,"Free movement uses the shared quantized random road position");
            c.Update(1f); State(c,HomeVisitorState.ThinkMove,"Free movement clamps to its target and returns to thinking");
            Need(v.Pos == new Vector3(7,0,0),"Free movement stays on the original road curve");
            c.Clear();
            Need(c.View == null && c.SpotManager == null && c.GetCurrentState() == HomeVisitorState.None
                && c.GetPreviousState() == HomeVisitorState.None && c.GetTime() == 0 && c.GetTargetPosPercent() == 0,
                "Pool release clears all original context fields");
        }
    }

    static void CheckImmediateAndClear()
    {
        using (var road = new Road(true)) {
            var c = new HomeVisitorController(); var v = new View();
            bool sawOccupied = false;
            c.Init(v,road.Manager,true,x => { x.MoveSpotImmediately(); sawOccupied = road.Spot.IsOccupied; });
            v.Loaded();
            Need(sawOccupied && v.Pos == road.Spot.TargetPos && v.Order == 9,"Immediate host callback occupies and positions before original state entry");
            State(c,HomeVisitorState.FreeMove,"Immediate initialization preserves ThinkMove entry release and same-frame selection");
            Need(!road.Spot.IsOccupied && !v.Calls.Contains("appear"),"Immediate initialization skips teleport appearance");
            c.Clear();
            c.SetSpotData(road.Spot); road.Spot.SetOccupied(true);
            // Set the real manager through normal initialization before interrupting an occupied state.
            c.Init(v,road.Manager,false,x => { }); v.Loaded();
            c.SetSpotData(road.Spot); c.ChangeState(HomeVisitorState.EnterSpot); c.Update(.5f);
            State(c,HomeVisitorState.Wait,"Interruption fixture reaches the original wait state");
            int callbacks = 0;
            c.Disappear(() => { callbacks++; c.Clear(); });
            State(c,HomeVisitorState.TeleportDisappear,"Removal enters disappearance before releasing its view");
            Need(road.Spot.IsOccupied && v.Calls[v.Calls.Count-1] == "disappear","Disappearance effect runs while stand ownership remains valid");
            c.Update(.25f); Need(callbacks == 0,"View survives until configured disappearance duration");
            c.Update(.25f); Need(callbacks == 1 && !road.Spot.IsOccupied,"Completion callback releases the pooled controller and stand");
            c.Update(10f); Need(callbacks == 1,"Cleared pooled context has no remaining update callback");
            c.Init(v,road.Manager,false,x => x.SetCreatePos()); v.Loaded();
            c.SetSpotData(road.Spot); road.Spot.SetOccupied(true); c.ChangeState(HomeVisitorState.ExitSpot);
            v.Order = 9; c.Clear();
            Need(v.Order == 0 && !road.Spot.IsOccupied,"Pool release during exit executes sorting restoration and stand release");
        }
    }

    static void CheckNoTransition()
    {
        using (var road = new Road(false)) {
            var c = new HomeVisitorController(); var v = new View();
            c.Init(v,road.Manager,true,x => x.SetCreatePos()); v.Loaded();
            c.Update(10); State(c,HomeVisitorState.EnterSpot,"Walking reaches a stand without a separate transition");
            Need(v.Pos == new Vector3(6,0,0) && v.Order == 0,"Disabled transition keeps the original road height and sorting");
            c.Update(0); State(c,HomeVisitorState.Wait,"Disabled transition enters wait on its next update");
            c.Update(1.5f); State(c,HomeVisitorState.ExitSpot,"Non-transition stand retains the authored stay duration");
            c.Update(0); State(c,HomeVisitorState.ThinkMove,"Non-transition exit frees its stand on the next update");
            Need(!road.Spot.IsOccupied && !v.Calls.Contains("reset"),"Disabled transition never invents a sorting restoration");
            c.Clear();
        }
    }

    static void CheckFreeMove()
    {
        using (var road = new Road(false,false)) {
            var c = new HomeVisitorController(); var v = new View();
            c.Init(v,road.Manager,true,x => x.SetCreatePos()); v.Loaded();
            State(c,HomeVisitorState.FreeMove,"No free stand selects original random road movement");
            Need(v.Facing == new Vector3(7,0,0),"Free movement faces its sampled target");
            v.SetPos(new Vector3(9,0,0));
            Need(!c.MoveToTargetPosPercent(.7f,.25f),"Reverse movement continues until its target");
            Near(v.Pos.x,8.5f,"Reverse movement retains the original sign and speed");
            Need(c.MoveToTargetPosPercent(.7f,10),"Reverse overshoot completes at its target");
            Near(v.Pos.x,7f,"Reverse overshoot clamps instead of moving beyond the target");
            c.Clear();
        }
    }
}
