using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEngine;

namespace Zjcs.Presentation.World
{
    internal sealed class Map13OfflinePlayerConditionEvaluator
    {
        private readonly Dictionary<int, Map13RuntimePlayerConditionData> conditions;
        private readonly Func<int, long> itemCount;
        private readonly Func<string, int> storyCount;
        private readonly Func<string, int> storyStatus;
        private readonly Func<int, int> stageWinCount;
        private readonly Func<int, int, int> regionProgress;
        private readonly Func<string, bool> completedTag;
        private readonly Func<int, int> demonLayerQuery;
        private readonly Func<int> playerLevelQuery;
        private readonly Func<int> playerSubRankQuery;
        private readonly Func<string, long> itemTypeCountQuery;
        private readonly Func<float> playerHpPercentQuery;
        private readonly Func<int> holdEquipCountQuery;
        private readonly Func<string[], int> holdSkillCountQuery;

        public Map13OfflinePlayerConditionEvaluator(Map13RuntimePlayerCondition[] source,
            Func<int, long> itemCount, Func<string, int> storyCount, Func<string, int> storyStatus,
            Func<int, int> stageWinCount, Func<int, int, int> regionProgress, Func<string, bool> completedTag,
            Func<int, int> demonLayerQuery = null, Func<int> playerLevelQuery = null,
            Func<int> playerSubRankQuery = null, Func<string, long> itemTypeCountQuery = null,
            Func<float> playerHpPercentQuery = null, Func<int> holdEquipCountQuery = null,
            Func<string[], int> holdSkillCountQuery = null)
        {
            if (source == null) throw new ArgumentNullException(nameof(source));
            conditions = source.ToDictionary(value => value.ClassId, value => value.Condition);
            this.itemCount = itemCount ?? throw new ArgumentNullException(nameof(itemCount));
            this.storyCount = storyCount ?? throw new ArgumentNullException(nameof(storyCount));
            this.storyStatus = storyStatus ?? throw new ArgumentNullException(nameof(storyStatus));
            this.stageWinCount = stageWinCount ?? throw new ArgumentNullException(nameof(stageWinCount));
            this.regionProgress = regionProgress ?? throw new ArgumentNullException(nameof(regionProgress));
            this.completedTag = completedTag ?? throw new ArgumentNullException(nameof(completedTag));
            this.demonLayerQuery = demonLayerQuery ?? (_ => 0);
            this.playerLevelQuery = playerLevelQuery ?? (() => 0);
            this.playerSubRankQuery = playerSubRankQuery ?? (() => 0);
            this.itemTypeCountQuery = itemTypeCountQuery ?? (_ => 0);
            this.playerHpPercentQuery = playerHpPercentQuery ?? (() => 1f);
            this.holdEquipCountQuery = holdEquipCountQuery ?? (() => 0);
            this.holdSkillCountQuery = holdSkillCountQuery ?? (_ => 0);
        }

        public bool EvaluateConditionId(int conditionId) => EvaluateCondition(Find(conditionId), 0);

        public bool Evaluate(string type, Map13RuntimePlayerConditionData parameters, int[] compositeIds, int not)
        {
            if (string.IsNullOrWhiteSpace(type))
                throw new InvalidDataException("Official Map13 player condition node is malformed.");
            type = type.Trim();
            bool matched;
            if (type == "CompositeOr")
            {
                matched = compositeIds != null && compositeIds.Length > 0
                    && compositeIds.Any(id => EvaluateCondition(Find(id), 0));
            }
            else matched = EvaluateDirect(type + "Condition", parameters);
            return not == 0 ? matched : !matched;
        }

        private bool EvaluateCondition(Map13RuntimePlayerConditionData value, int depth)
        {
            if (value == null || depth > 32)
                throw new InvalidDataException("Official Map13 player condition graph is invalid.");
            if (value._type == "CompositeOrCondition")
                return (value.Ids ?? Array.Empty<int>()).Any(id => EvaluateCondition(Find(id), depth + 1));
            return EvaluateDirect(value._type, value);
        }

        private bool EvaluateDirect(string type, Map13RuntimePlayerConditionData value)
        {
            if (value == null) throw new InvalidDataException("Official Map13 player condition parameters are malformed: " + type);
            switch (type)
            {
                case "HasItemCondition":
                    int itemId = value.ItemId > 0 ? value.ItemId : value.ClassId;
                    return Compare(itemCount(itemId), string.IsNullOrEmpty(value.Op) ? ">=" : value.Op, Math.Max(1, value.Count));
                case "HasItemTypeCondition":
                    return Compare(itemTypeCountQuery(value.ItemType), string.IsNullOrEmpty(value.Op) ? ">=" : value.Op, Math.Max(1, value.Count));
                case "LevelCondition": return Compare(playerLevelQuery(), string.IsNullOrEmpty(value.Op) ? ">=" : value.Op, value.Level);
                case "SubRankCondition": return Compare(playerSubRankQuery(), string.IsNullOrEmpty(value.Op) ? ">=" : value.Op, ParseSubRank(value.SubRank));
                case "StoryCountCondition": return Compare(storyCount(value.StoryKey), string.IsNullOrEmpty(value.Op) ? ">=" : value.Op, value.Count);
                case "StoryStatusCondition": return storyStatus(value.StoryKey) == ParseStoryStatus(value.Status);
                case "StagePassCondition": return Compare(stageWinCount(value.StageId), string.IsNullOrEmpty(value.Op) ? ">=" : value.Op, 1);
                case "DemonBattleLayerPassCondition":
                    return demonLayerQuery(value.EntryIndex) >= value.TargetLayer;
                case "WorldMapProgressCondition":
                    if ((value.MapClassId != 10 && value.MapClassId != 11 && value.MapClassId != 13) || value.Region < 0)
                        throw new InvalidDataException("Unsupported official Map" + value.MapClassId + " world-progress condition target.");
                    return Compare(regionProgress(value.MapClassId, value.Region), ">=", value.Progress);
                case "MapLogicEntityEndByTagCondition": return completedTag(value.Tag);
                case "HpPercentCondition":
                    return CompareFloat(playerHpPercentQuery(), string.IsNullOrEmpty(value.Op) ? ">=" : value.Op, value.Percent);
                case "HoldEquipCondition":
                    return holdEquipCountQuery() >= value.Count;
                case "HoldSkillCondition":
                    return holdSkillCountQuery(value.SkillTypes) >= value.Count;
                default: throw new InvalidDataException("Unsupported official Map13 player condition: " + type);
            }
        }

        private static int ParseSubRank(string name)
        {
            if (string.IsNullOrWhiteSpace(name)) return 0;
            if (int.TryParse(name, out int numeric)) return numeric;
            switch (name.Trim().ToLowerInvariant())
            {
                case "none": return 0;
                case "norank": return 1;
                case "blackiron1": return 2;
                case "blackiron2": return 3;
                case "blackiron3": return 4;
                case "bronze1": return 5;
                case "bronze2": return 6;
                case "bronze3": return 7;
                case "silver1": return 8;
                case "silver2": return 9;
                case "silver3": return 10;
                case "gold1": return 11;
                case "gold2": return 12;
                case "gold3": return 13;
                case "saint1": return 14;
                case "saint2": return 15;
                case "saint3": return 16;
                case "legend1": return 17;
                case "legend2": return 18;
                case "legend3": return 19;
                default: throw new InvalidDataException("Unsupported official SubRank condition value: " + name);
            }
        }

        private Map13RuntimePlayerConditionData Find(int id)
        {
            if (id <= 0 || !conditions.TryGetValue(id, out Map13RuntimePlayerConditionData value))
                throw new InvalidDataException("Official Map13 player condition is not loaded: " + id);
            return value;
        }

        private static int ParseStoryStatus(string value)
        {
            if (int.TryParse(value, out int status) && status >= 0 && status <= 2) return status;
            switch (value)
            {
                case "None": return 0;
                case "Playing": return 1;
                case "End": return 2;
                default: throw new InvalidDataException("Unsupported official story status: " + value);
            }
        }

        private static bool Compare(long left, string operation, long right)
        {
            switch (operation)
            {
                case "=":
                case "==": return left == right;
                case "!=": return left != right;
                case ">": return left > right;
                case "<": return left < right;
                case ">=": return left >= right;
                case "<=": return left <= right;
                default: throw new InvalidDataException("Unsupported official condition comparison: " + operation);
            }
        }

        private static bool CompareFloat(float left, string operation, float right)
        {
            switch (operation)
            {
                case "=":
                    return left.Equals(right);
                case "!=": return !left.Equals(right);
                case ">": return left.CompareTo(right) > 0;
                case "<": return left.CompareTo(right) < 0;
                case "<=": return left.CompareTo(right) <= 0;
                default: return left.CompareTo(right) >= 0;
            }
        }
    }
}
