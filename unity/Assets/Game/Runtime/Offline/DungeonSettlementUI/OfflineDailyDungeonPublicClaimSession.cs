using System;
using System.Linq;
using Zjcs.Official.DungeonSettlementUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.World;

namespace Zjcs.Offline.DungeonSettlementUI
{
    // A public-result window owns one pending claim. Private routes keep their
    // existing route-completion settlement and never enter this pending queue.
    public sealed class OfflineDailyDungeonPublicClaimSession : IDailyDungeonClaimHost, IDailyDungeonClaimPlayer, IDisposable
    {
        private readonly Func<DailyDungeonModule> currentModule;
        private readonly Func<string,int,DailyDungeonSettlementResult> commit;
        private readonly IDailyDungeonClaimWindows windows;
        private readonly Func<DateTime> clock;
        private readonly string claimId;
        private readonly int dungeonId;
        private string day;
        private int remaining, maximum;
        private bool disposed;
        public event Action<object> BenefitsUpdated, NewDayEntered;
        public event Action<int> OnUpdateDailyDungeonRemainCount;
        public IDailyDungeonClaimPlayer Player => this;
        public DateTime Now => clock();
        public int DailyFreeCount => Module.Catalog.settings.DailyDungeonDailyFreeCount;
        public bool IsResultEnded => true; // Construction requires a persisted, completed pending result.
        private DailyDungeonModule Module => currentModule() ?? throw new InvalidOperationException("The local dungeon module is unavailable.");

        public OfflineDailyDungeonPublicClaimSession(Func<DailyDungeonModule> currentModule,
            Func<string,int,DailyDungeonSettlementResult> commit, string claimId,
            IDailyDungeonClaimWindows windows, Func<DateTime> clock)
        {
            this.currentModule=currentModule ?? throw new ArgumentNullException(nameof(currentModule));
            this.commit=commit ?? throw new ArgumentNullException(nameof(commit));
            this.windows=windows ?? throw new ArgumentNullException(nameof(windows));
            this.clock=clock ?? throw new ArgumentNullException(nameof(clock));
            this.claimId=claimId ?? throw new ArgumentNullException(nameof(claimId));
            var pending=Module.PendingClaims.SingleOrDefault(value=>value!=null&&value.id==claimId);
            if(pending?.run==null||pending.run.grade<=0||Module.ResolveLevel(pending.run.dungeonId,pending.run.difficulty)?.IsPrivateRoute!=false)
                throw new ArgumentException("A saved public dungeon result is required.",nameof(claimId));
            dungeonId=pending.run.dungeonId;Module.RefreshDailyEntries(Now);ReadSnapshot();
        }

        public int GetDailyDungeonRemainCount() => Module.RemainEntries;
        public int GetDailyDungeonRemainBuyCount() => Module.EntryAllowance().PurchaseRemaining;
        public int GetTodayDailyDungeonMaxTimes()
        {
            int reserved=Module.PendingClaims.SingleOrDefault(value=>value!=null&&value.id==claimId)?.awardTimes??0;
            return reserved>0?reserved:Module.MaxAwardTimesPerClaim;
        }
        public bool IsSameDay(DateTime first,DateTime second) => OfflineRefreshClock.DayStart(first)==OfflineRefreshClock.DayStart(second);
        public bool DailyDungeonCanReceiveReward(int id) => !disposed&&id==dungeonId
            &&Module.PendingClaims.Any(value=>value!=null&&value.id==claimId)
            &&!Module.PendingClaims.Any(value=>value!=null&&value.id!=claimId&&value.awardTimes>0);
        public void SystemMessage(string key) => windows.SystemMessage(key);
        public void PopupBuyCountDialog() => windows.BuyCount();
        public void PopupConfirmDialog(Action<IDailyDungeonClaimConfirmDialog> configure) => windows.Confirm(configure);
        public void ClaimPrivate(Action succeeded) => throw new InvalidOperationException("Private routes settle through their route-completion transaction.");

        public void Claim(int times,Action<int> completed)
        {
            if(disposed)throw new ObjectDisposedException(nameof(OfflineDailyDungeonPublicClaimSession));
            var result=commit(claimId,times);
            // Consume this transaction's snapshot before notifying the view.
            // A confirmed receipt has no pending claim to auto-confirm again.
            ReadSnapshot();
            completed?.Invoke(result.Committed?0:-1); // -1 is a local failure, not an official server code.
            windows.ClaimCompleted(result);
        }

        public void Refresh()
        {
            if(disposed)return;
            string oldDay=day;int oldRemaining=remaining,oldMaximum=maximum;Module.RefreshDailyEntries(Now);ReadSnapshot();
            if(day!=oldDay)NewDayEntered?.Invoke(this);
            if(maximum!=oldMaximum)BenefitsUpdated?.Invoke(this);
            if(remaining!=oldRemaining&&Module.PendingClaims.Any(value=>value!=null&&value.id==claimId))
                OnUpdateDailyDungeonRemainCount?.Invoke(remaining);
        }
        private void ReadSnapshot()
        {
            day=Module.Save.localDate;
            remaining=Module.RemainEntries;maximum=GetTodayDailyDungeonMaxTimes();
        }
        public void Dispose(){disposed=true;BenefitsUpdated=null;NewDayEntered=null;OnUpdateDailyDungeonRemainCount=null;}
    }
}
