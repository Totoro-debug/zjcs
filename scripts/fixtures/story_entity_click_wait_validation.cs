using System;
using System.Collections.Generic;
using Zjcs.Offline.Story;

static class StoryEntityClickWaitValidation
{
    sealed class Lease : IDisposable
    {
        Action release;
        public Lease(Action release) { this.release = release; }
        public void Dispose() { var action = release; release = null; action?.Invoke(); }
    }
    static void Require(bool value, string message) { if (!value) throw new Exception(message); }
    public static void Check()
    {
        foreach (bool cancel in new[] { false, true })
        {
            var order = new List<string>(); Action click = null; bool inRange = false;
            var wait = StoryEntityClickWait.Wait(() => inRange,
                callback => { click = callback; order.Add("subscribe"); return new Lease(() => { click = null; order.Add("unsubscribe"); }); },
                () => order.Add("open"), () => order.Add("close"), () => order.Add("invisible"));
            Require(wait.MoveNext() && string.Join(",", order) == "subscribe,open", "Subscribe before opening the official target mask");
            click(); Require(wait.MoveNext(), "Rejected out-of-range click cannot advance");
            inRange = true; Require(wait.MoveNext(), "Arrival alone cannot advance an entity-click guide");
            click(); inRange = false; click();
            Require(wait.MoveNext(), "Original callback rechecks the target range on each notification");
            if (!cancel)
            {
                inRange = true; click(); Require(!wait.MoveNext(), "Accepted click advances at the next story update");
            }
            (wait as IDisposable).Dispose();
            Require(click == null && order.Contains("invisible") == !cancel, "Release subscription on cancellation; invisible mask only after success");
            Require(string.Join(",", order) == (cancel ? "subscribe,open,close,unsubscribe" : "subscribe,open,close,invisible,unsubscribe"), "Preserve original success mask handoff and subscription release order");
        }
        Console.WriteLine("Story entity clicks: range rejection, arrival without click, repeated notifications, cancellation and mask handoff passed.");
    }
}
