using System;
using System.Collections.Generic;
using Zjcs.Offline.Story;

static class StorySkillDragGuideValidation
{
    sealed class Lease : IDisposable
    { Action release; public Lease(Action release) { this.release = release; } public void Dispose() { var f=release;release=null;f?.Invoke(); } }
    sealed class Context : IStorySkillDragContext
    {
        public bool SkillContentAvailable = true;
        bool IStorySkillDragContext.SkillContentAvailable => SkillContentAvailable;
        public bool HasPair = true;
        public object Source = new object(), Target = new object();
        public Action Started, Succeeded, Failed;
        public readonly List<string> Order = new List<string>();
        public bool TryGetFirstTwoItems(int type, out object first, out object second)
        { Order.Add("items:" + type); first = HasPair ? Source : null; second = HasPair ? Target : null; return HasPair; }
        public IDisposable ObserveDragStarted(Action callback) { Order.Add("listen:start");Started=callback;return new Lease(()=>Started=null); }
        public IDisposable ObserveExchangeSucceeded(Action callback) { Order.Add("listen:success");Succeeded=callback;return new Lease(()=>Succeeded=null); }
        public IDisposable ObserveExchangeFailed(Action callback) { Order.Add("listen:fail");Failed=callback;return new Lease(()=>Failed=null); }
        public void ResetMask() => Order.Add("mask:reset");
        public void OpenSourceMask(object source) { if(Started==null||Succeeded==null||Failed==null)throw new Exception("Subscribe before guide activation."); Order.Add(source==Source?"mask:source":"mask:wrong"); }
        public void CloseMask() => Order.Add("mask:close");
        public void ActivateDragGuide(object source, object target) => Order.Add(source==Source&&target==Target?"guide:active":"guide:wrong");
        public void StopDragGuide() => Order.Add("guide:stop");
        public void RestartDragGuide() => Order.Add("guide:restart");
        public void DeactivateDragGuide() => Order.Add("guide:inactive");
    }
    static void Require(bool value, string message) { if(!value)throw new Exception(message); }
    public static void Check()
    {
        var skipped = new Context { SkillContentAvailable = false };
        var noContent = StorySkillDragGuide.Run(skipped,100);
        Require(!noContent.MoveNext() && skipped.Order.Count==0,"Absent original skill content retains the source no-op branch.");
        var missing = new Context { HasPair = false };
        var noPair = StorySkillDragGuide.Run(missing,101);
        Require(!noPair.MoveNext() && missing.Order.Count==1 && missing.Order[0]=="items:101",
            "Missing exchange items do not fabricate a drag guide.");

        var context = new Context(); var wait = StorySkillDragGuide.Run(context,100);
        Require(wait.MoveNext() && context.Order.Contains("guide:active"),"Use the first two actual same-type items.");
        context.Started(); context.Failed();
        Require(wait.MoveNext() && context.Order.Contains("guide:stop") && context.Order.Contains("guide:restart"),
            "Actual drag start stops animation; a rejected exchange restarts the guide.");
        context.Started(); context.Succeeded();
        Require(!wait.MoveNext(),"Only the original successful-exchange callback advances the guide.");
        (wait as IDisposable).Dispose();
        Require(context.Started==null&&context.Succeeded==null&&context.Failed==null
            &&context.Order[context.Order.Count-2]=="guide:inactive"&&context.Order[context.Order.Count-1]=="mask:close",
            "Completion releases every observer, guide animation and source mask.");

        context = new Context(); wait = StorySkillDragGuide.Run(context,100); Require(wait.MoveNext(),"Start cancellable guide.");
        (wait as IDisposable).Dispose();
        Require(context.Started==null&&context.Succeeded==null&&context.Failed==null
            &&context.Order[context.Order.Count-2]=="guide:inactive"&&context.Order[context.Order.Count-1]=="mask:close",
            "Cancellation releases observers, guide animation and source mask.");
        Console.WriteLine("Story skill drag guide: source eligibility, original slot ordering, drag/failure/success callbacks, and cancellation cleanup passed.");
    }
}
