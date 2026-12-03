using System;
using System.IO;
using Zjcs.Offline.Progression;

namespace Zjcs.Offline.HomeHudUI
{
    // No second save file or cached mutable ledger. The main profile owns the
    // task instances, daily counters and random stream in the same commit.
    public sealed class OfflineHomeDelegateTaskSession
    {
        readonly OfflineMainlineProgressSession profile;
        readonly OfflineHomeDelegateTaskData data;
        readonly Func<OfflineMainlineSave, bool> unlocked;
        readonly Func<OfflineMainlineSave, OfflineHomeDelegateTaskConditionContext> conditionContext;
        readonly Func<long> initialSeed;
        readonly OfflineHomeDelegateTaskRewards rewards;

        public OfflineHomeDelegateTaskSession(OfflineMainlineProgressSession profile, OfflineHomeDelegateTaskData data,
            Func<OfflineMainlineSave, bool> unlocked,
            Func<OfflineMainlineSave, OfflineHomeDelegateTaskConditionContext> conditionContext,
            Func<long> initialSeed = null)
        {
            this.profile = profile ?? throw new ArgumentNullException(nameof(profile));
            this.data = data ?? throw new ArgumentNullException(nameof(data));
            this.unlocked = unlocked ?? throw new ArgumentNullException(nameof(unlocked));
            this.conditionContext = conditionContext ?? throw new ArgumentNullException(nameof(conditionContext));
            this.initialSeed = initialSeed ?? NewSeed;
            rewards = new OfflineHomeDelegateTaskRewards(data);
        }

        public OfflineHomeDelegateTaskRefresh.State Read()
        {
            profile.Reload();
            return Read(profile.Save);
        }

        public ProgressionResult Refresh(DateTime localNow)
        {
            profile.Reload();
            if (!unlocked(profile.Save)) return Result(ProgressionResultStatus.NotReady);
            long boundary = OfflineRefreshClock.DayStart(localNow).Ticks;
            var saved = Read(profile.Save);
            if (saved.LastRefreshBoundaryTicks >= boundary) return Result(ProgressionResultStatus.Unchanged);
            string eventId = "delegate:refresh:" + boundary.ToString(System.Globalization.CultureInfo.InvariantCulture);
            if (profile.Save.Player.AppliedInventoryEventIds.Contains(eventId))
                throw new InvalidDataException("A delegate refresh receipt has no matching task checkpoint.");
            return profile.ApplyInventoryTransaction(eventId, next => {
                if (!unlocked(next)) throw new InvalidOperationException("The delegate function is not unlocked.");
                var context = conditionContext(next) ?? throw new InvalidOperationException("Delegate acquisition owners are not bound.");
                var conditions = new OfflineHomeDelegateTaskConditions(data, context);
                var candidate = OfflineHomeDelegateTaskRefresh.Prepare(Read(next), data, localNow,
                    OfflineRefreshClock.DayStart, conditions.IsMet, initialSeed);
                if (candidate == null) throw new InvalidOperationException("The delegate refresh checkpoint changed.");
                rewards.Initialize(candidate, next.Player.Level, next.Player.SubRank);
                next.Tasks.DelegateStateJson = OfflineHomeDelegateTaskRefresh.Write(candidate, data);
            });
        }

        OfflineHomeDelegateTaskRefresh.State Read(OfflineMainlineSave save)
            => OfflineHomeDelegateTaskRefresh.Read(save.Tasks.DelegateStateJson, data);

        static ProgressionResult Result(ProgressionResultStatus status) => new ProgressionResult { Status = status };
        static long NewSeed()
        {
            long seed;
            do { seed = BitConverter.ToInt64(Guid.NewGuid().ToByteArray(), 0); } while (seed == 0);
            return seed;
        }
    }
}
