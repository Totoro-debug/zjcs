using System;
using System.Collections;

namespace Zjcs.Offline.Story
{
    public interface IStorySkillDragContext
    {
        bool SkillContentAvailable { get; }
        bool TryGetFirstTwoItems(int itemType, out object first, out object second);
        IDisposable ObserveDragStarted(Action started);
        IDisposable ObserveExchangeSucceeded(Action succeeded);
        IDisposable ObserveExchangeFailed(Action failed);
        void ResetMask();
        void OpenSourceMask(object source);
        void CloseMask();
        void ActivateDragGuide(object source, object target);
        void StopDragGuide();
        void RestartDragGuide();
        void DeactivateDragGuide();
    }

    // MapSkillDragGuideNode: the source graph advances only after a successful
    // exchange; failed drops restart the real UI hint, and no skill is moved here.
    public static class StorySkillDragGuide
    {
        public static IEnumerator Run(IStorySkillDragContext context, int itemType)
        {
            if (context == null) throw new ArgumentNullException(nameof(context));
            if (!context.SkillContentAvailable) yield break;
            if (!context.TryGetFirstTwoItems(itemType, out object first, out object second)
                || first == null || second == null) yield break;

            bool completed = false;
            using (context.ObserveDragStarted(context.StopDragGuide))
            using (context.ObserveExchangeSucceeded(() => completed = true))
            using (context.ObserveExchangeFailed(context.RestartDragGuide))
            {
                context.ResetMask();
                context.OpenSourceMask(first);
                context.ActivateDragGuide(first, second);
                try { while (!completed) yield return null; }
                finally
                {
                    context.DeactivateDragGuide();
                    context.CloseMask();
                }
            }
        }
    }
}
