using System;
using System.Collections;

namespace Zjcs.Offline.Story
{
    public static class StoryMapClickWait
    {
        // ClickMapPosNode.OnClickSuc intentionally accepts the first successful
        // movement notification regardless of position or logical-click origin.
        public static IEnumerator Wait(Action resetMask, Action openMask, Action closeMask,
            Func<Action, IDisposable> subscribe, bool needMask)
        {
            bool clicked = false;
            IDisposable subscription = null;
            resetMask();
            try
            {
                if (needMask) openMask();
                subscription = subscribe(() =>
                {
                    if (clicked) return;
                    clicked = true;
                    subscription?.Dispose();
                    if (needMask) closeMask();
                });
                while (!clicked) yield return null;
            }
            finally
            {
                subscription?.Dispose();
                closeMask();
            }
        }
    }
}
