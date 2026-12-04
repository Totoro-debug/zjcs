using System;
using System.Collections;

namespace Zjcs.Offline.Story
{
    public static class StoryEntityClickWait
    {
        public static IEnumerator Wait(Func<bool> acceptClick, Func<Action, IDisposable> subscribe,
            Action openMask, Action closeMask, Action setInvisibleMask)
        {
            bool clicked = false, maskClosed = false;
            // OnStart subscribes before InternalRun opens the target mask.
            using (subscribe(() => clicked = acceptClick()))
            {
                try
                {
                    openMask();
                    while (!clicked) yield return null;
                    closeMask();
                    maskClosed = true;
                    setInvisibleMask();
                }
                finally { if (!maskClosed) closeMask(); }
            }
        }
    }
}
