using System;
using System.Collections.Generic;
using Zjcs.Offline.Story;

static class StoryEquipmentWearGuideValidation
{
    sealed class Lease : IDisposable
    {
        Action release;
        public Lease(Action release) { this.release = release; }
        public void Dispose() { var action = release; release = null; action?.Invoke(); }
    }
    sealed class List : IStoryEquipmentWearList
    {
        public object FirstItemRect { get; set; }
        public bool Drag = true;
        public void SetScrollDragEnabled(bool enabled) { Drag = enabled; }
    }
    sealed class Comparison : IStoryEquipmentWearComparison
    { public object WearButtonRect { get; } = new object(); }
    sealed class Context : IStoryEquipmentWearContext
    {
        public bool DetailWindowAvailable => true;
        public readonly System.Collections.Generic.List<int> EligibleQueries = new System.Collections.Generic.List<int>();
        public readonly System.Collections.Generic.List<string> Steps = new System.Collections.Generic.List<string>();
        public Action<IStoryEquipmentWearList> ListOpened;
        public Action<IStoryEquipmentWearComparison> ComparisonOpened;
        public Action ComparisonClosed;
        public bool IsComparisonOpen { get; set; } = true;
        public bool IsEquipped(int position) => position == 10;
        public bool HasWearableItems(int position) { EligibleQueries.Add(position); return position != 11; }
        public object SlotRect(int position) => position;
        public IDisposable ObserveListOpened(Action<IStoryEquipmentWearList> opened)
        { ListOpened = opened; return new Lease(() => ListOpened = null); }
        public IDisposable ObserveComparisonOpened(Action<IStoryEquipmentWearComparison> opened)
        { ComparisonOpened = opened; return new Lease(() => ComparisonOpened = null); }
        public IDisposable ObserveComparisonClosed(Action closed)
        { ComparisonClosed = closed; return new Lease(() => ComparisonClosed = null); }
        public void OpenMask(object target, StoryEquipmentWearMask mask)
        {
            if (mask == StoryEquipmentWearMask.Slot && ListOpened == null
                || mask == StoryEquipmentWearMask.Item && ComparisonOpened == null)
                throw new Exception("Observe the original window event before accepting its click.");
            Steps.Add("mask:" + mask);
        }
        public void CloseMask() { Steps.Add("close"); }
    }
    static void Require(bool value, string message) { if (!value) throw new Exception(message); }
    public static void Check()
    {
        // Cancel at each asynchronous boundary; no synthetic window or equip
        // operation can satisfy the stage in place of its actual notification.
        for (int cancelAt = 0; cancelAt <= 4; cancelAt++)
        {
            var context = new Context();
            var list = new List();
            var wait = StoryEquipmentWearGuide.Run(context, new[] { 10, 11, 12, 13 }, true);
            Require(wait.MoveNext() && string.Join(",", context.EligibleQueries) == "11,12",
                "Skip occupied positions before querying candidates; preserve configured order.");
            Require(wait.MoveNext() && context.ComparisonOpened == null,
                "No list notification keeps the guide at its original slot.");
            if (cancelAt >= 1)
            {
                context.ListOpened(list);
                Require(wait.MoveNext() && !list.Drag && context.ListOpened == null,
                    "A real list-open notification disables drag, then waits for its first rendered row.");
            }
            if (cancelAt >= 2)
            {
                list.FirstItemRect = new object();
                Require(wait.MoveNext() && context.ComparisonOpened != null,
                    "The rendered first row opens only the comparison wait.");
            }
            if (cancelAt >= 3)
            {
                context.ComparisonOpened(new Comparison());
                Require(wait.MoveNext() && context.ComparisonClosed != null,
                    "The actual comparison window exposes its wear button and waits for close.");
            }
            if (cancelAt == 4)
            {
                context.ComparisonClosed();
                Require(wait.MoveNext() && context.ListOpened != null
                    && string.Join(",", context.EligibleQueries) == "11,12,13",
                    "Comparison close proceeds to the next configured position.");
                var next = new List { FirstItemRect = new object() };
                context.ListOpened(next); Require(wait.MoveNext(), "Next position waits for its comparison.");
                context.ComparisonOpened(new Comparison()); Require(wait.MoveNext(), "Next comparison waits for close.");
                context.ComparisonClosed(); Require(!wait.MoveNext() && next.Drag,
                    "Finish restores the final list's original drag state.");
            }
            (wait as IDisposable).Dispose();
            Require(context.ListOpened == null && context.ComparisonOpened == null && context.ComparisonClosed == null,
                "Completion and cancellation detach every active observer.");
            Require(cancelAt == 0 || cancelAt == 4 || list.Drag, "Cancellation restores the active list drag state.");
            Require(context.Steps[context.Steps.Count - 1] == "close", "Cancellation and completion release the target mask.");
        }
        Console.WriteLine("Story equipment wear: configured slot order, eligibility, real window waits, row readiness, cancellation and cleanup passed.");
    }
}
