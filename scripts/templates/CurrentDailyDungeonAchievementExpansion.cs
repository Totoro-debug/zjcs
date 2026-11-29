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
