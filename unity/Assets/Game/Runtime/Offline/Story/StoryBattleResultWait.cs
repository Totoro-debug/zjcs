namespace Zjcs.Offline.Story
{
    // WaitGameResultNode observes game/result notifications; it does not start a game.
    // Keep the first result, including a leave notification, until this invocation ends.
    public sealed class StoryBattleResultWait
    {
        private readonly int stageId;
        public string Port { get; private set; }

        public StoryBattleResultWait(int stageId, bool leaveOnOutsideBattle, bool hasGame)
        {
            this.stageId = stageId;
            if (leaveOnOutsideBattle && !hasGame) Port = "Leave";
        }

        public void OnResult(int resultStageId, bool won)
        {
            if (Port == null && (stageId <= 0 || stageId == resultStageId))
                Port = won ? "Win" : "Lost";
        }

        public void OnGameChanged(bool hasGame)
        {
            if (Port == null && !hasGame) Port = "Leave";
        }
    }
}
