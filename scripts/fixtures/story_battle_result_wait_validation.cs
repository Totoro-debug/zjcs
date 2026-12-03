using System;
using Zjcs.Offline.Story;

static class StoryBattleResultWaitValidation
{
    static void Require(bool value, string message)
    { if (!value) throw new Exception(message); }

    public static void Check()
    {
        foreach (int stage in new[] { -1, 0, 1001 })
        {
            var waiting = new StoryBattleResultWait(stage, false, false);
            Require(waiting.Port == null, "No leave merely because the node starts outside a game");
            waiting.OnGameChanged(true);
            Require(waiting.Port == null, "Entering a game is not its result");
            if (stage > 0)
            {
                waiting.OnResult(2001, true);
                Require(waiting.Port == null, "Unrelated stage does not satisfy a specific wait");
            }
            waiting.OnResult(1001, true);
            Require(waiting.Port == "Win", "Matching result, including wildcard stage, selects Win");
            waiting.OnGameChanged(false);
            waiting.OnResult(1001, false);
            Require(waiting.Port == "Win", "Destroying the game and later results cannot overwrite Win");
            var lost = new StoryBattleResultWait(stage, false, true);
            lost.OnResult(1001, false);
            lost.OnGameChanged(false);
            Require(lost.Port == "Lost", "Loss precedes the game-destroy notification");
            var leave = new StoryBattleResultWait(stage, false, true);
            leave.OnGameChanged(false);
            leave.OnResult(1001, true);
            Require(leave.Port == "Leave", "A leave notification wins over later results");
            Require(new StoryBattleResultWait(stage, true, false).Port == "Leave",
                "Configured LeaveOnOutsideBattle is immediate");
            Require(new StoryBattleResultWait(stage, true, true).Port == null,
                "LeaveOnOutsideBattle does not leave an active game");
        }
        Console.WriteLine("Story battle waits: wildcard/specific stages, outside entry, win/loss/leave and first-result ordering passed.");
    }
}
