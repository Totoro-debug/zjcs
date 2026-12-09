using System;
using System.Collections;

namespace Zjcs.Offline.Story
{
    // WaitMapIsFront: reset and block input, then wait for both map foreground
    // and hidden loading splash. Unlike WaitEnterGameNode there is no final frame.
    public static class StoryMapFrontWait
    {
        public static IEnumerator Run(Func<bool> isFront, Func<bool> splashHidden,
            Func<double> time, Action resetMask, Action<bool> mask)
        {
            resetMask();
            mask(true);
            double deadline = time() + 10;
            while (!isFront() || !splashHidden())
            {
                if (time() >= deadline)
                    throw new TimeoutException("Official story map foreground wait exceeded ten seconds.");
                yield return null;
            }
            // The original node leaves its mask for the succeeding node to reset.
        }
    }
}
