using System;

namespace Zjcs.Offline.HomeHudUI
{
    // PlayerTaskRecordDataWrap's daily/extra-count ordering. The save owner
    // supplies the shared day-boundary function and commits the returned state
    // together with task instances, inventory and random state.
    public static class OfflineHomeDelegateTaskDailyRecord
    {
        [Serializable]
        public sealed class State
        {
            public int CompletedCount, ExtraCount;
            public DateTime LastUpdate;
        }

        public static int Completed(State state, DateTime now, Func<DateTime, DateTime, bool> sameDay)
        {
            Validate(state, sameDay);
            return sameDay(state.LastUpdate, now) ? state.CompletedCount : 0;
        }

        public static int Extra(State state, DateTime now, Func<DateTime, DateTime, bool> sameDay)
        {
            Validate(state, sameDay);
            if (sameDay(state.LastUpdate, now)) return state.ExtraCount;
            return state.ExtraCount > state.CompletedCount ? state.ExtraCount - state.CompletedCount : 0;
        }

        public static int Remaining(State state, DateTime now, int initialCount, Func<DateTime, DateTime, bool> sameDay)
        {
            int value = initialCount + Extra(state, now, sameDay) - Completed(state, now, sameDay);
            return value >= 0 ? value : 0;
        }

        public static State Update(State state, DateTime now, Func<DateTime, DateTime, bool> sameDay,
            int addCompleted = 0, int addExtra = 0)
        {
            Validate(state, sameDay);
            bool current = sameDay(state.LastUpdate, now);
            return new State {
                CompletedCount = Completed(state, now, sameDay) + addCompleted,
                ExtraCount = Extra(state, now, sameDay) + addExtra,
                LastUpdate = current ? state.LastUpdate : now
            };
        }

        public static bool CanFinishMore(State state, DateTime now, int initialCount, bool hasAddCountItem,
            Func<DateTime, DateTime, bool> sameDay)
            => hasAddCountItem || Remaining(state, now, initialCount, sameDay) > 0;

        public static bool CanContinueMore(State state, DateTime now, int initialCount, bool hasAddCountItem,
            int activeCount, int maximumCount, Func<DateTime, DateTime, bool> sameDay)
            => CanFinishMore(state, now, initialCount, hasAddCountItem, sameDay) || activeCount < maximumCount;

        static void Validate(State state, Func<DateTime, DateTime, bool> sameDay)
        {
            if (state == null) throw new ArgumentNullException(nameof(state));
            if (sameDay == null) throw new ArgumentNullException(nameof(sameDay));
        }
    }
}
