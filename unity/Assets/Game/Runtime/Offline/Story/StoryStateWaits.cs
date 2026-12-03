using System;
using System.Collections;

namespace Zjcs.Offline.Story
{
    public static class StoryStateWaits
    {
        // WaitEnterGameNode: the readiness test includes initialized fight root
        // and hidden splash. Timeout uses scaled delta time; then wait one frame.
        public static IEnumerator EnterGame(Func<bool> ready, Func<double> time,
            Action resetMask, Action<bool> mask, bool needMask)
        {
            resetMask();
            if (needMask) mask(true);
            try
            {
                double deadline = time() + 10;
                while (!ready())
                {
                    if (time() >= deadline) throw new TimeoutException("Official story battle entry exceeded ten seconds.");
                    yield return null;
                }
                yield return null;
            }
            finally { if (needMask) mask(false); }
        }

        // WaitPlayerMoveStateNode queries the current action after 0.2 scaled
        // seconds. An already stopped player still waits for that initial delay.
        public static IEnumerator PlayerAction(Func<bool> hasAction, bool revert, Func<double> time,
            Action resetMask, Action<bool> mask, bool needMask)
        {
            resetMask();
            if (needMask) mask(true);
            try
            {
                double until = time() + .2f;
                while (time() < until) yield return null;
                while (hasAction() == revert) yield return null;
            }
            finally { if (needMask) mask(false); }
        }
    }
}
