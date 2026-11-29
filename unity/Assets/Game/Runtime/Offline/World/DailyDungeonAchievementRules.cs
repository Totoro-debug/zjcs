using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEngine;

namespace Zjcs.Offline.World
{
    [Serializable]
    public sealed class DailyDungeonAchievementReward
    {
        public int ItemId;
        public long Count;
    }

    [Serializable]
    public sealed class DailyDungeonAchievementDefinition
    {
        public int Id;
        public int RequiredCount;
        public int CycleIncrement;
        public int CycleCount;
        public DailyDungeonAchievementReward[] Rewards;
    }

    [Serializable]
    internal sealed class DailyDungeonAchievementDocument
    {
        public string Manifest;
        public int Group;
        public int AchievementType;
        public DailyDungeonAchievementDefinition[] Rows;
    }

    public enum DailyDungeonAchievementState
    {
        Processing,
        Completed,
        Received
    }

    public sealed class DailyDungeonAchievementMilestone
    {
        public int Index { get; internal set; }
        public int SourceId { get; internal set; }
        public int RequiredCount { get; internal set; }
        public IReadOnlyList<DailyDungeonAchievementReward> Rewards { get; internal set; }
        public DailyDungeonAchievementState State { get; internal set; }
    }

    public sealed class DailyDungeonAchievementRules
    {
        private const string ExpectedManifest = "911_156995";
        private readonly DailyDungeonAchievementMilestone[] milestones;

        private DailyDungeonAchievementRules(DailyDungeonAchievementMilestone[] values)
        {
            milestones = values;
        }

        public static DailyDungeonAchievementRules LoadDefault()
        {
            TextAsset asset = Resources.Load<TextAsset>("Dungeons/daily-dungeon-achievements");
            if (asset == null)
                throw new FileNotFoundException("Official daily dungeon achievement rules are missing.");
            DailyDungeonAchievementDocument document = JsonUtility.FromJson<DailyDungeonAchievementDocument>(asset.text);
            if (document == null || document.Manifest != ExpectedManifest || document.Group != 39
                || document.AchievementType != 22 || document.Rows == null)
                throw new InvalidDataException("Official daily dungeon achievement rules failed validation.");

            DailyDungeonAchievementDefinition[] rows = document.Rows;
            var result = ExpandCurrentRows(rows);
            if (result.Count < 5 || result.Any(value => value.RequiredCount <= 0
                || value.Rewards.Count == 0 || value.Rewards.Any(reward => reward == null
                    || reward.ItemId <= 0 || reward.Count <= 0)))
                throw new InvalidDataException("Official daily dungeon achievement milestones are invalid.");
            return new DailyDungeonAchievementRules(result.ToArray());
        }

        private static List<DailyDungeonAchievementMilestone> ExpandCurrentRows(DailyDungeonAchievementDefinition[] rows)
        {
            // AchievementRawInfoParser.BuildSegments: CycleCount belongs to the
            // first increment row; the previous segment supplies its base count.
            var result = new List<DailyDungeonAchievementMilestone>();
            var increments = new List<DailyDungeonAchievementDefinition>();
            int cycleCount = 0;
            foreach (DailyDungeonAchievementDefinition row in rows.OrderBy(value => value.Id))
            {
                if (row == null) throw new InvalidDataException("Original dungeon achievement row is missing.");
                if (row.CycleIncrement == 0)
                {
                    if (row.CycleCount > 0) throw new InvalidDataException("A single achievement cannot open a cycle.");
                    FlushCycle();
                    result.Add(Create(result.Count, row, row.RequiredCount));
                    continue;
                }
                if (row.CycleIncrement < 0) throw new InvalidDataException("Original dungeon achievement increment is invalid.");
                if (row.CycleCount > 0)
                {
                    FlushCycle();
                    if (result.Count == 0) throw new InvalidDataException("An achievement cycle requires its preceding base.");
                    cycleCount = row.CycleCount;
                }
                else if (increments.Count == 0) throw new InvalidDataException("An achievement increment has no cycle opener.");
                increments.Add(row);
            }
            FlushCycle();
            return result;

            void FlushCycle()
            {
                if (increments.Count == 0) return;
                int length = checked(cycleCount * increments.Count);
                if (checked(result.Count + length) > 1048575)
                    throw new InvalidDataException("Original achievement cycle exceeds its index space.");
                int count = result[result.Count - 1].RequiredCount;
                for (int index = 0; index < length; index++)
                {
                    DailyDungeonAchievementDefinition row = increments[index % increments.Count];
                    count = checked(count + row.CycleIncrement);
                    result.Add(Create(result.Count, row, count));
                }
                increments.Clear();
            }
        }


        public IReadOnlyList<DailyDungeonAchievementMilestone> Visible(long progress,
            IEnumerable<int> claimedIndexes, int showCount = 5, bool showReceived = false)
        {
            progress = Math.Max(0L, progress);
            showCount = Math.Max(1, showCount);
            var claimed = new HashSet<int>(claimedIndexes ?? Array.Empty<int>());
            int gotMax = claimed.Where(index => index >= 0 && index < milestones.Length)
                .DefaultIfEmpty(0).Max();
            int canMax = milestones.Where(value => value.RequiredCount <= progress)
                .Select(value => value.Index).DefaultIfEmpty(0).Max();
            int start = gotMax > 0 ? Math.Max(0, gotMax - showCount) : 0;
            int end = Math.Min(milestones.Length - 1, canMax + showCount);
            var visible = new List<DailyDungeonAchievementMilestone>();
            for (int index = start; index <= end; index++)
            {
                DailyDungeonAchievementMilestone row = milestones[index];
                bool received = claimed.Contains(index);
                if (received && !showReceived) continue;
                visible.Add(new DailyDungeonAchievementMilestone
                {
                    Index = row.Index,
                    SourceId = row.SourceId,
                    RequiredCount = row.RequiredCount,
                    Rewards = row.Rewards,
                    State = received ? DailyDungeonAchievementState.Received
                        : row.RequiredCount <= progress ? DailyDungeonAchievementState.Completed
                        : DailyDungeonAchievementState.Processing
                });
            }
            return visible.OrderByDescending(value => value.State == DailyDungeonAchievementState.Completed ? 3
                    : value.State == DailyDungeonAchievementState.Processing ? 2 : 1)
                .ThenBy(value => value.Index).Take(showCount).ToArray();
        }

        public DailyDungeonAchievementMilestone Find(int index)
            => index < 0 || index >= milestones.Length ? null : milestones[index];

        private static DailyDungeonAchievementMilestone Create(int index,
            DailyDungeonAchievementDefinition row, int requiredCount)
        {
            if (row == null || row.Id <= 0 || requiredCount <= 0 || row.Rewards == null)
                throw new InvalidDataException("Official daily dungeon achievement row is invalid.");
            return new DailyDungeonAchievementMilestone
            {
                Index = index,
                SourceId = row.Id,
                RequiredCount = requiredCount,
                Rewards = row.Rewards.ToArray()
            };
        }
    }
}
