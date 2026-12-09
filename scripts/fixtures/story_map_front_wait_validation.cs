using System;
using Zjcs.Offline.Story;

public static class StoryMapFrontWaitValidation
{
    private static void Require(bool value, string message)
    { if (!value) throw new InvalidOperationException(message); }

    public static void Check()
    {
        double time = 0;
        bool front = false, hidden = false, masked = false;
        int resets = 0;
        var wait = StoryMapFrontWait.Run(() => front, () => hidden, () => time,
            () => resets++, value => masked = value);
        Require(wait.MoveNext() && masked && resets == 1, "Block input before waiting for the map");
        front = true;
        Require(wait.MoveNext(), "Foreground alone cannot complete while loading");
        front = false; hidden = true;
        Require(wait.MoveNext(), "Hidden splash alone cannot complete while the map is behind");
        front = true;
        Require(!wait.MoveNext() && masked, "Both states complete without an extra frame; the next node owns the mask");

        front = false; time = 0;
        wait = StoryMapFrontWait.Run(() => front, () => hidden, () => time,
            () => resets++, value => masked = value);
        Require(wait.MoveNext(), "Begin timeout probe");
        time = 9.999;
        Require(wait.MoveNext(), "Preserve the whole ten seconds");
        time = 10;
        bool timedOut = false;
        try { wait.MoveNext(); } catch (TimeoutException) { timedOut = true; }
        Require(timedOut && masked, "Timeout propagates to the story abort path without advancing");

        time = 0;
        wait = StoryMapFrontWait.Run(() => front, () => hidden, () => time,
            () => resets++, value => masked = value);
        Require(wait.MoveNext(), "Begin cancellation probe");
        ((IDisposable)wait).Dispose();
        front = true;
        Require(!wait.MoveNext(), "Disposed wait cannot resume when the map becomes ready");
        wait = StoryMapFrontWait.Run(() => true, () => true, () => time,
            () => resets++, value => masked = value);
        Require(!wait.MoveNext() && masked && resets == 4, "Already displayed map completes synchronously after masking");
    }
}
