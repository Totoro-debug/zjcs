using System;
using System.Collections.Generic;
using System.Linq;
using Zjcs.Official.HomeActorSchedule;

namespace Zjcs.Offline.Home
{
    [Serializable]
    public sealed class OfflineHomeRandomRewardClock
    {
        public int Type;
        public double NextRefreshUnixSeconds;
        public double IntervalSeconds;
        public bool WaitingForSlot;
    }

    // The confirmed single-player cycle: one eligible slot per type and period.
    // Clocks, choices and RNG belong to the same home-save transaction.
    public static class OfflineHomeRandomRewardCycles
    {
        public static void Advance(OfflineHomeSave save,
            IReadOnlyList<OfflineHomeRandomRewardDefinition> definitions, double from, double now)
        {
            var groups = definitions.GroupBy(value => value.Type).Select(group => group.ToArray()).ToArray();
            foreach (var group in groups)
            {
                var clock = save.RandomRewardClocks.FirstOrDefault(value => value.Type == group[0].Type);
                if (clock == null)
                {
                    clock = new OfflineHomeRandomRewardClock {
                        Type = group[0].Type, IntervalSeconds = Interval(group[0], save)
                    };
                    clock.NextRefreshUnixSeconds = After(from, clock.IntervalSeconds);
                    // Carry the earliest still-pending legacy empty-slot deadline.
                    // Mature rewards and receipts are never recreated or removed.
                    if (save.RandomRewardClockVersion == 0)
                    {
                        var slots = new HashSet<int>(group.Select(value => value.Slot));
                        double legacy = save.RandomRewards.Where(value => slots.Contains(value.Slot)
                            && value.ItemId == 0 && value.NextRefreshUnixSeconds > from)
                            .Select(value => value.NextRefreshUnixSeconds).DefaultIfEmpty(double.MaxValue).Min();
                        if (legacy != double.MaxValue) clock.NextRefreshUnixSeconds = legacy;
                    }
                    save.RandomRewardClocks.Add(clock);
                }
                if (Available(save, group).Length == 0)
                {
                    clock.WaitingForSlot = true;
                    clock.NextRefreshUnixSeconds = 0;
                }
                else if (clock.WaitingForSlot)
                {
                    clock.WaitingForSlot = false;
                    clock.NextRefreshUnixSeconds = After(now, clock.IntervalSeconds);
                }
            }
            save.RandomRewardClockVersion = 1;

            // Process both types in time order, so offline replay and small live
            // checkpoints consume the same persisted random sequence.
            while (true)
            {
                OfflineHomeRandomRewardClock next = null;
                OfflineHomeRandomRewardDefinition[] selected = null;
                foreach (var group in groups)
                {
                    var clock = save.RandomRewardClocks.First(value => value.Type == group[0].Type);
                    if (clock.WaitingForSlot || clock.NextRefreshUnixSeconds > now) continue;
                    if (next == null || clock.NextRefreshUnixSeconds < next.NextRefreshUnixSeconds)
                    {
                        next = clock;
                        selected = group;
                    }
                }
                if (next == null) return;
                var available = Available(save, selected);
                var definition = available[Range(save, 0, available.Length)];
                var choice = Choose(definition, save);
                var slot = save.RandomRewards.FirstOrDefault(value => value.Slot == definition.Slot);
                if (slot == null) save.RandomRewards.Add(slot = new OfflineHomeRandomRewardSlot { Slot = definition.Slot });
                slot.ItemId = choice.ItemId;
                slot.Count = choice.Count;
                slot.NextRefreshUnixSeconds = 0; // Legacy field; the type owns the clock.
                double due = next.NextRefreshUnixSeconds;
                next.IntervalSeconds = Interval(selected[0], save);
                next.NextRefreshUnixSeconds = After(due, next.IntervalSeconds);
                if (Available(save, selected).Length == 0)
                {
                    next.WaitingForSlot = true;
                    next.NextRefreshUnixSeconds = 0;
                }
            }
        }

        public static void ReleaseCapacity(OfflineHomeSave save,
            IReadOnlyList<OfflineHomeRandomRewardDefinition> definitions, int type, double now)
        {
            var clock = save.RandomRewardClocks.FirstOrDefault(value => value.Type == type);
            if (clock == null || !clock.WaitingForSlot) return;
            var group = definitions.Where(value => value.Type == type).ToArray();
            if (group.Length == 0 || Available(save, group).Length == 0) return;
            clock.WaitingForSlot = false;
            clock.NextRefreshUnixSeconds = After(now, clock.IntervalSeconds);
        }

        public static void Rewind(OfflineHomeSave save, double seconds)
        {
            foreach (var clock in save.RandomRewardClocks)
                if (!clock.WaitingForSlot)
                    clock.NextRefreshUnixSeconds = Math.Max(0, clock.NextRefreshUnixSeconds - seconds);
        }

        static OfflineHomeRandomRewardDefinition[] Available(OfflineHomeSave save,
            OfflineHomeRandomRewardDefinition[] group)
        {
            var slots = new HashSet<int>(group.Select(value => value.Slot));
            var occupied = new HashSet<int>(save.RandomRewards.Where(value => value.ItemId > 0
                && slots.Contains(value.Slot)).Select(value => value.Slot));
            if (occupied.Count >= group[0].MaximumCount) return Array.Empty<OfflineHomeRandomRewardDefinition>();
            return group.Where(value => value.Unlocked && value.Rewards.Count > 0
                && !occupied.Contains(value.Slot)).ToArray();
        }

        static double Interval(OfflineHomeRandomRewardDefinition definition, OfflineHomeSave save)
            => HomeScheduleRandom.Range((float)definition.MinimumIntervalSeconds,
                (float)definition.MaximumIntervalSeconds, (start, end) => Range(save, start, end));

        static int Range(OfflineHomeSave save, int start, int end)
        {
            ulong state = unchecked((ulong)save.RandomState);
            state = unchecked(state * 6364136223846793005UL + 1442695040888963407UL);
            save.RandomState = unchecked((long)state);
            return start + (int)(state % (uint)(end - start));
        }

        static OfflineHomeRewardChoice Choose(OfflineHomeRandomRewardDefinition definition, OfflineHomeSave save)
        {
            int total = definition.Rewards.Sum(value => value.Weight);
            ulong state = unchecked((ulong)save.RandomState);
            if (state == 0) state = 0x9e3779b97f4a7c15UL;
            state ^= state << 13;
            state ^= state >> 7;
            state ^= state << 17;
            save.RandomState = unchecked((long)state);
            int roll = (int)(state % (uint)total);
            foreach (var reward in definition.Rewards)
            {
                roll -= reward.Weight;
                if (roll < 0) return reward;
            }
            return definition.Rewards[definition.Rewards.Count - 1];
        }

        static double After(double time, double interval)
        {
            double result = time + interval;
            return result > time ? result : double.MaxValue;
        }
    }
}
