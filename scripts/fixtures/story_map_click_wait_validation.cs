using System;
using System.Collections.Generic;
using Zjcs.Offline.Story;

static class StoryMapClickWaitValidation
{
    sealed class Lease : IDisposable
    {
        Action release;
        public Lease(Action release) { this.release = release; }
        public void Dispose() { var value = release; release = null; value?.Invoke(); }
    }
    static void Require(bool value, string message) { if (!value) throw new Exception(message); }
    public static void Check()
    {
        foreach (bool mask in new[] { false, true })
        foreach (bool cancel in new[] { false, true })
        {
            var order = new List<string>(); Action click = null; int subscriptions = 0;
            var wait = StoryMapClickWait.Wait(() => order.Add("reset"), () => order.Add("open"), () => order.Add("close"),
                callback => { subscriptions++; click = callback; order.Add("subscribe");
                    return new Lease(() => { subscriptions--; order.Add("unsubscribe"); }); }, mask);
            Require(wait.MoveNext() && subscriptions == 1, "Map click does not complete without successful movement");
            Require(string.Join(",", order) == (mask ? "reset,open,subscribe" : "reset,subscribe"), "Preserve mask-before-listener order");
            Require(wait.MoveNext(), "Frames alone cannot complete the click wait");
            if (!cancel)
            {
                click();
                Require(subscriptions == 0, "Unsubscribe immediately on successful movement");
                string before = string.Join(",", order); click();
                Require(string.Join(",", order) == before, "Duplicate notifications are inert");
                Require(!wait.MoveNext(), "Successful movement completes without waiting for arrival");
            }
            (wait as IDisposable).Dispose();
            Require(subscriptions == 0 && order[order.Count - 1] == "close", "Completion and cancellation release listener and rectangle mask");
        }
        Console.WriteLine("Story map clicks: mask/listener order, successful-move wait, immediate unsubscribe, duplicates and cancellation passed.");
    }
}
