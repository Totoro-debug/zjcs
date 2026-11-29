using System;

namespace Zjcs.Official.DungeonSettlementUI
{
    public sealed class DailyDungeonClaimBattleInfo
    {
        public int DungeonBattleId;
    }

    public sealed class DailyDungeonClaimResultInfo
    {
        public DailyDungeonDifficulty Difficulty;
        public DateTime CreateTime;
    }

    public sealed class DailyDungeonClaimTextArgs
    {
        public readonly string Key;
        public readonly object[] Args;
        public DailyDungeonClaimTextArgs(string key, params object[] args) { Key=key; Args=args; }
    }

    public interface IDailyDungeonClaimPlayer
    {
        event Action<int> OnUpdateDailyDungeonRemainCount;
        int GetDailyDungeonRemainCount();
        int GetDailyDungeonRemainBuyCount();
        int GetTodayDailyDungeonMaxTimes();
        bool IsResultEnded { get; }
        bool DailyDungeonCanReceiveReward(int dungeonBattleId);
    }

    public interface IDailyDungeonClaimConfirmDialog
    {
        void Init(DailyDungeonClaimTextArgs text, Action confirmed);
        void SetHintTextKey(DailyDungeonClaimTextArgs text);
    }

    // Original event, player, clock, dialog and request services cross this
    // boundary. The local host owns inventory transactions and saved receipts.
    public interface IDailyDungeonClaimHost
    {
        event Action<object> BenefitsUpdated;
        event Action<object> NewDayEntered;
        IDailyDungeonClaimPlayer Player { get; }
        int DailyFreeCount { get; }
        DateTime Now { get; }
        bool IsSameDay(DateTime first, DateTime second);
        void SystemMessage(string key);
        void PopupBuyCountDialog();
        void PopupConfirmDialog(Action<IDailyDungeonClaimConfirmDialog> configure);
        void ClaimPrivate(Action succeeded);
        void Claim(int times, Action<int> completed);
    }
}
