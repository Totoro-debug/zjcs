using System;
using Zjcs.Offline.Story;

static class StoryStateWaitValidation
{
    static void Require(bool value, string message)
    { if (!value) throw new Exception(message); }

    public static void Check()
    {
        foreach (bool useMask in new[] { false, true })
        {
            double time = 0;
            bool ready = false, masked = false;
            int resets = 0;
            var entry = StoryStateWaits.EnterGame(() => ready, () => time, () => resets++, value => masked = value, useMask);
            Require(entry.MoveNext() && resets == 1 && masked == useMask, "Entry resets the original mask before waiting");
            time = 9;
            Require(entry.MoveNext(), "No early timeout");
            ready = true;
            Require(entry.MoveNext() && masked == useMask, "Readiness still waits one complete frame");
            Require(!entry.MoveNext() && !masked, "Entry releases its mask after the extra frame");
            ready = false; time = 0;
            entry = StoryStateWaits.EnterGame(() => ready, () => time, () => resets++, value => masked = value, useMask);
            Require(entry.MoveNext(), "Start timeout probe");
            time = 10;
            bool timedOut = false;
            try { entry.MoveNext(); } catch (TimeoutException) { timedOut = true; }
            Require(timedOut && !masked, "Ten-second timeout releases the mask");
            time = 0;
            entry = StoryStateWaits.EnterGame(() => ready, () => time, () => resets++, value => masked = value, useMask);
            entry.MoveNext(); (entry as IDisposable).Dispose();
            Require(!masked, "Cancellation releases the entry mask");

            foreach (bool revert in new[] { false, true })
            {
                bool action = revert; int queries = 0; time = 0;
                var movement = StoryStateWaits.PlayerAction(() => { queries++; return action; }, revert,
                    () => time, () => resets++, value => masked = value, useMask);
                Require(movement.MoveNext() && queries == 0, "Do not query action state before the delay");
                time = .1;
                Require(movement.MoveNext() && queries == 0, "Preserve the entire initial delay");
                time = .201;
                Require(movement.MoveNext() && queries == 1, "Query the live action after the initial delay");
                action = !revert;
                Require(!movement.MoveNext() && !masked, "Both normal and inverted state waits complete correctly");
                time = 0;
                movement = StoryStateWaits.PlayerAction(() => action, revert,
                    () => time, () => resets++, value => masked = value, useMask);
                Require(movement.MoveNext(), "An already satisfied action must still wait 0.2 seconds");
                (movement as IDisposable).Dispose();
                Require(!masked, "Cancelling movement wait releases its mask");
            }
        }
        Console.WriteLine("Story state waits: readiness frame, ten-second timeout, movement delay/inversion, masks and cancellation passed.");
    }
}
