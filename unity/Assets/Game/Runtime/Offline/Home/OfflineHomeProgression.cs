using System;
using System.Collections.Generic;
using System.Linq;
using Zjcs.Offline.State;

namespace Zjcs.Offline.Home
{
    /// <summary>Official ``FurnitureBase.EFurnitureState``.</summary>
    public enum HomeFurnitureState
    {
        Locked = 0,
        RepairNotice = 1,
        CanRepair = 2,
        Functional = 3
    }

    public sealed class HomeLevelUpResult
    {
        public bool Success;
        public bool CanApply;
        public int Level;
        public List<HomeCostEntry> Costs = new List<HomeCostEntry>();
        public string Error = string.Empty;
    }

    /// <summary>
    /// Home furniture and hang-up rules ported from ``FurnitureBase``,
    /// ``BaseHangUpFurniture`` and ``HangUpLevelUpPanel``.  Every mutation goes
    /// through <see cref="OfflineHomeIncomeSession.Mutate"/> so a failed save
    /// leaves the previous state untouched.
    /// </summary>
    public sealed class OfflineHomeProgression
    {
        private readonly OfficialHomeRules rules;

        public OfflineHomeProgression(OfficialHomeRules rules)
        {
            this.rules = rules ?? throw new ArgumentNullException(nameof(rules));
        }

        public OfficialHomeRules Rules => rules;

        public HomeFurnitureState FurnitureState(OfflineHomeIncomeSession session, int type,
            HomeConditionContext context)
        {
            if (session == null) throw new ArgumentNullException(nameof(session));
            if (rules.HasFurniture(type, session.OwnsFurniture(type))) return HomeFurnitureState.Functional;
            HomeFurnitureRecord record = rules.FurnitureOf(type);
            if (record == null) return HomeFurnitureState.Locked;
            if (rules.IsMet(record.unlock, context)) return HomeFurnitureState.CanRepair;
            if (!rules.IsMet(record.repairNotice, context)) return HomeFurnitureState.Locked;
            return HomeFurnitureState.RepairNotice;
        }

        /// <summary>FurnitureBase.DoRepair → FurnitureRepairDialog confirmation.</summary>
        public bool RepairFurniture(OfflineHomeIncomeSession session, int type, HomeConditionContext context,
            Func<int, long> itemCount, Func<IReadOnlyList<HomeCostEntry>, bool> consume,
            Action<IReadOnlyList<HomeCostEntry>> refund, string receipt, bool unlockNoticePending = false)
        {
            if (session == null) throw new ArgumentNullException(nameof(session));
            if (FurnitureState(session, type, context) != HomeFurnitureState.CanRepair) return false;
            HomeFurnitureRecord record = rules.FurnitureOf(type);
            if (record == null) return false;
            var costs = (record.repairCost ?? Array.Empty<HomeCostEntry>())
                .Where(cost => cost != null && cost.itemId > 0 && cost.count > 0).ToArray();
            foreach (HomeCostEntry cost in costs)
                if (itemCount != null && itemCount(cost.itemId) < cost.count) return false;
            if (costs.Length > 0 && (consume == null || refund == null || !consume(costs))) return false;
            if (!session.Mutate(receipt, save =>
                {
                    OfflineHomeFurnitureEntry entry = save.Furniture.FirstOrDefault(value => value.Type == type);
                    if (entry == null)
                    {
                        entry = new OfflineHomeFurnitureEntry { Type = type };
                        save.Furniture.Add(entry);
                    }
                    entry.Owned = true;
                    entry.UnlockNoticePending |= unlockNoticePending;
                }))
            {
                if (costs.Length > 0) refund?.Invoke(costs);
                return false;
            }
            return true;
        }

        public bool TryAutoRepairFurniture(OfflineHomeIncomeSession session, int type,
            HomeConditionContext context, string receipt)
        {
            HomeFurnitureRecord record = rules.FurnitureOf(type);
            if (record?.autoRepair == null || record.autoRepair._type == "NoneCondition"
                || !rules.IsMet(record.autoRepair, context)
                || FurnitureState(session, type, context) != HomeFurnitureState.CanRepair) return false;
            if ((record.repairCost ?? Array.Empty<HomeCostEntry>()).Any(cost => cost != null && cost.count > 0)
                || (record.additionalRepair?.Length ?? 0) > 0)
                throw new NotSupportedException("Automatic furniture costs or additional repairs require their own committed owner.");
            return RepairFurniture(session, type, context, null, null, null, receipt, true);
        }

        public bool AcknowledgeFurnitureUnlock(OfflineHomeIncomeSession session, int type, string receipt)
        {
            if (!session.Furniture.Any(value => value.Type == type && value.Owned && value.UnlockNoticePending)) return false;
            return session.Mutate(receipt, save => save.Furniture.Single(value => value.Type == type).UnlockNoticePending = false);
        }

        public bool UnlockHangUp(OfflineHomeIncomeSession session, int hangUpId, HomeConditionContext context,
            string receipt)
        {
            HomeHangUpRecord record = rules.HangUp(hangUpId);
            if (record == null || session.IsHangUpUnlocked(hangUpId)) return false;
            if (!rules.IsMet(record.unlock, context)) return false;
            return session.Mutate(receipt, save =>
            {
                OfflineHomeHangUpEntry entry = save.HangUps.FirstOrDefault(value => value.HangUpId == hangUpId);
                if (entry == null)
                {
                    entry = new OfflineHomeHangUpEntry { HangUpId = hangUpId };
                    save.HangUps.Add(entry);
                }
                entry.Unlocked = true;
                entry.Level = Math.Max(1, entry.Level);
                if (record.initialExtraRewardSeconds > 0)
                {
                    OfflineHomeIncomeEntry income = save.Income.FirstOrDefault(value => value.HangUpId == hangUpId);
                    if (income == null)
                    {
                        income = new OfflineHomeIncomeEntry { HangUpId = hangUpId };
                        save.Income.Add(income);
                    }
                    income.StoredSeconds = Math.Max(income.StoredSeconds, record.initialExtraRewardSeconds);
                }
            });
        }

        public int HangUpLevel(OfflineHomeIncomeSession session, HomeHangUpRecord record, int blessingLevel)
        {
            if (record == null) return 1;
            return record.useBlessingLevel ? rules.HasIncomeConfiguration ? blessingLevel : Math.Max(1, blessingLevel)
                : session.HangUpLevel(record.id);
        }

        public HomeLevelUpResult LevelUp(OfflineHomeIncomeSession session, int hangUpId,
            HomeConditionContext context, int blessingLevel, Func<int, long> itemCount,
            Func<IReadOnlyList<HomeCostEntry>, bool> consume, Action<IReadOnlyList<HomeCostEntry>> refund,
            string receipt)
            => LevelUp(session, hangUpId, context, blessingLevel, itemCount, consume, refund, receipt, 1);

        public HomeLevelUpResult LevelUp(OfflineHomeIncomeSession session, int hangUpId,
            HomeConditionContext context, int blessingLevel, Func<int, long> itemCount,
            Func<IReadOnlyList<HomeCostEntry>, bool> consume, Action<IReadOnlyList<HomeCostEntry>> refund,
            string receipt, int levels)
        {
            HomeLevelUpResult result = CheckLevelUp(session, hangUpId, context, blessingLevel, itemCount, levels);
            if (!result.CanApply) return result;
            int targetLevel = result.Level;
            if (result.Costs.Count > 0 && (consume == null || refund == null || !consume(result.Costs)))
            {
                result.CanApply = false;
                result.Error = "items";
                return result;
            }
            if (!session.Mutate(receipt, save =>
                {
                    OfflineHomeHangUpEntry entry = save.HangUps.FirstOrDefault(value => value.HangUpId == hangUpId);
                    if (entry == null) throw new InvalidOperationException("The hang-up is not unlocked.");
                    entry.Level = targetLevel;
                }))
            {
                if (result.Costs.Count > 0) refund?.Invoke(result.Costs);
                result.Success = false;
                result.Error = "save";
                return result;
            }
            result.Success = true;
            return result;
        }

        public HomeLevelUpResult CheckLevelUp(OfflineHomeIncomeSession session, int hangUpId,
            HomeConditionContext context, int blessingLevel, Func<int, long> itemCount)
            => CheckLevelUp(session, hangUpId, context, blessingLevel, itemCount, 1);

        public HomeLevelUpResult CheckLevelUp(OfflineHomeIncomeSession session, int hangUpId,
            HomeConditionContext context, int blessingLevel, Func<int, long> itemCount, int levels)
        {
            var result = new HomeLevelUpResult();
            if (levels <= 0) { result.Error = "invalid_levels"; return result; }
            HomeHangUpRecord record = rules.HangUp(hangUpId);
            if (record == null) { result.Error = "unknown_hang_up"; return result; }
            if (!record.canLevelUp) { result.Error = "not_levelable"; return result; }
            if (!session.IsHangUpUnlocked(hangUpId)) { result.Error = "locked"; return result; }
            if (!rules.IsMet(record.unlock, context)) { result.Error = "condition"; return result; }
            int level = session.HangUpLevel(hangUpId);
            int maximum = rules.MaxHangUpLevel(hangUpId);
            int homeLimit = rules.FurnitureLevelUpLimit(blessingLevel);
            if (level + levels > maximum) { result.Error = "max_level"; result.Level = level; return result; }
            if (level + levels > homeLimit) { result.Error = "home_level"; result.Level = level; return result; }

            var aggregated = new Dictionary<int, long>();
            var orderedIds = new List<int>();
            for (int step = 1; step <= levels; step++)
            {
                HomeHangUpUpgradeRecord upgrade = rules.Upgrade(hangUpId, level + step);
                if (upgrade?.cost == null) continue;
                foreach (HomeCostEntry cost in upgrade.cost)
                {
                    if (cost == null || cost.itemId <= 0 || cost.count <= 0) continue;
                    if (!aggregated.ContainsKey(cost.itemId)) orderedIds.Add(cost.itemId);
                    aggregated[cost.itemId] = (aggregated.TryGetValue(cost.itemId, out long prev) ? prev : 0L) + cost.count;
                }
            }
            var costs = orderedIds.Select(id => new HomeCostEntry { itemId = id, count = aggregated[id] }).ToList();
            result.Costs = costs;
            foreach (HomeCostEntry cost in costs)
                if (itemCount == null || itemCount(cost.itemId) < cost.count) { result.Error = "items"; return result; }
            result.CanApply = true;
            result.Level = level + levels;
            return result;
        }

        public int CalcLevelUpNum(OfflineHomeIncomeSession session, int hangUpId,
            HomeConditionContext context, int blessingLevel, Func<int, long> itemCount,
            int maxLevel, int calcMaxLevelUp)
        {
            if (calcMaxLevelUp <= 0) return 0;
            HomeHangUpRecord record = rules.HangUp(hangUpId);
            if (record == null || !record.canLevelUp || !session.IsHangUpUnlocked(hangUpId)) return 0;
            if (!rules.IsMet(record.unlock, context)) return 0;
            int level = session.HangUpLevel(hangUpId);
            int cap = Math.Min(maxLevel, Math.Min(rules.MaxHangUpLevel(hangUpId), rules.FurnitureLevelUpLimit(blessingLevel)));
            int count = 0;
            var needed = new Dictionary<int, long>();
            while (count < calcMaxLevelUp && level + count + 1 <= cap)
            {
                HomeHangUpUpgradeRecord upgrade = rules.Upgrade(hangUpId, level + count + 1);
                if (upgrade?.cost != null)
                {
                    foreach (HomeCostEntry cost in upgrade.cost)
                    {
                        if (cost == null || cost.itemId <= 0 || cost.count <= 0) continue;
                        needed[cost.itemId] = (needed.TryGetValue(cost.itemId, out long prev) ? prev : 0L) + cost.count;
                    }
                }
                bool affordable = true;
                foreach (KeyValuePair<int, long> pair in needed)
                {
                    if (itemCount == null || itemCount(pair.Key) < pair.Value)
                    {
                        affordable = false;
                        break;
                    }
                }
                if (!affordable) break;
                count++;
            }
            return count;
        }

        /// <summary>Builds the income catalog from the current furniture and hang-up state.</summary>
        public OfflineHomeIncomeDefinition[] BuildIncomeDefinitions(OfflineHomeIncomeSession session,
            HomeConditionContext context, int blessingLevel)
        {
            var result = new List<OfflineHomeIncomeDefinition>();
            foreach (HomeHangUpRecord record in rules.HangUps)
            {
                if (record.levelRuleId <= 0) continue;
                HomeHangUpRewardRecord reward = rules.HangUpReward(record.rewardId);
                if (reward == null) continue;
                int level = HangUpLevel(session, record, blessingLevel);
                double levelNumber = rules.LevelNumber(record.levelRuleId, level);
                if (levelNumber <= 0 && !rules.HasIncomeConfiguration) levelNumber = 1;
                HomeRewardRuleRecord rule = rules.SelectRewardRule(reward.rewardRuleId, context);
                if (rule == null || rule.ids == null || rule.ids.Length == 0) continue;
                bool autoUnlocked = record.initAutoUnlock || record.unlock == null
                    || record.unlock._type == "NoneCondition" || record.unlock._type == "AlwaysCondition";
                bool unlocked = (session.IsHangUpUnlocked(record.id) || autoUnlocked) && rules.IsMet(record.unlock, context);
                if (record.bindFurniture >= 0 && !rules.HasFurniture(record.bindFurniture,
                    session.OwnsFurniture(record.bindFurniture))) unlocked = false;
                HomeFastHangUpRecord fast = rules.FastHangUp(record.fastHangUpId);
                result.Add(new OfflineHomeIncomeDefinition
                {
                    HangUpId = record.id,
                    OutputItemId = rule.ids[0],
                    OutputItemIds = rule.ids,
                    OutputWeights = rule.weights,
                    FastHangUpId = record.fastHangUpId,
                    FreeFastForwardLimit = fast?.freeTimes ?? 0,
                    FreeFastForwardLimited = rules.IsFunctionLimited(53, record.fastHangUpId),
                    FreeFastForwardHours = fast?.freeHours ?? 0,
                    Unlocked = unlocked,
                    Rule = new HangUpIncomeRule
                    {
                        EffectPercentPropertyId = record.effectPercentProp,
                        EffectFixedPropertyId = record.effectFixedProp,
                        FinallyEffectPercentPropertyId = record.finallyEffectPercentProp,
                        IsCart = record.bindFurniture == 10,
                        HourlyOutput = reward.hourlyOutput,
                        LevelNum = levelNumber,
                        MaxStoreHours = rules.IncomeMaxStoreHours(record.levelRuleId, level)
                    }
                });
            }
            return result.ToArray();
        }

        public OfflineHomeRandomRewardDefinition[] BuildRandomRewardDefinitions(OfflineHomeIncomeSession session,
            HomeConditionContext context)
        {
            HomeRewardTypesData data = rules.Rewards;
            if (data == null) return Array.Empty<OfflineHomeRandomRewardDefinition>();
            var result = new List<OfflineHomeRandomRewardDefinition>();
            foreach (HomeRewardSlotRecord slot in data.slots)
            {
                HomeRewardGroupRecord group = (slot.groupIds ?? Array.Empty<int>())
                    .Select(id => data.groups.FirstOrDefault(value => value.groupId == id))
                    .FirstOrDefault(value => value != null);
                if (group == null) continue;
                HomeRewardTypeRecord type = data.types.FirstOrDefault(value => value.type == group.type);
                if (type == null) continue;
                var rewards = new List<OfflineHomeRewardChoice>();
                foreach (HomeRewardRuleRecord rule in rules.Data.rewardRules.Where(value => value.id == group.ruleId)
                             .OrderBy(value => value.order))
                {
                    if (!rules.IsMet(rule.condition, context)) continue;
                    for (int index = 0; index < rule.ids.Length; index++)
                    {
                        int weight = index < rule.weights.Length ? rule.weights[index] : 1000;
                        double count = index < rule.counts.Length ? rule.counts[index] : 1;
                        if (weight <= 0 || count <= 0) continue;
                        rewards.Add(new OfflineHomeRewardChoice
                        {
                            ItemId = rule.ids[index], Count = Math.Max(1, (long)Math.Round(count)), Weight = weight
                        });
                    }
                    if (rewards.Count > 0) break;
                }
                if (rewards.Count == 0) continue;
                bool unlocked = slot.furnitureLimit == 10000
                    || rules.HasFurniture(slot.furnitureLimit, session.OwnsFurniture(slot.furnitureLimit));
                result.Add(new OfflineHomeRandomRewardDefinition
                {
                    Slot = slot.slotId,
                    Type = group.type,
                    MinimumIntervalSeconds = type.minInterval,
                    MaximumIntervalSeconds = type.maxInterval,
                    MaximumCount = type.maxCount,
                    Unlocked = unlocked,
                    Rewards = rewards
                });
            }
            return result.ToArray();
        }

        public bool EquipSkin(OfflineHomeIncomeSession session, int category, int type, int skinItemId,
            Func<int, long> itemCount, string receipt)
        {
            bool valid;
            bool isDefault;
            switch (category)
            {
                case 0:
                    HomeFurnitureSkinRecord furniture = rules.Data.furnitureSkins.FirstOrDefault(value =>
                        value.skinItemId == skinItemId && value.furnitureType == type);
                    valid = furniture != null;
                    isDefault = furniture != null && furniture.isDefault;
                    break;
                case 1:
                    HomeThemeSkinRecord theme = rules.Data.themeSkins.FirstOrDefault(value =>
                        value.skinItemId == skinItemId && value.themeType == type);
                    valid = theme != null;
                    isDefault = theme != null && theme.isDefault;
                    break;
                case 2:
                    HomeEnvironmentSkinRecord environment = rules.Data.environmentSkins.FirstOrDefault(value =>
                        value.skinItemId == skinItemId && value.environmentType == type);
                    valid = environment != null;
                    isDefault = environment != null && environment.isDefault;
                    break;
                default:
                    return false;
            }
            if (!valid || (!isDefault && (itemCount == null || itemCount(skinItemId) <= 0))) return false;
            return session.Mutate(receipt, save =>
            {
                OfflineHomeSkinSelection entry = save.Skins.FirstOrDefault(value =>
                    value.Category == category && value.Type == type);
                if (entry == null)
                {
                    entry = new OfflineHomeSkinSelection { Category = category, Type = type };
                    save.Skins.Add(entry);
                }
                entry.SkinItemId = skinItemId;
            });
        }

        public int CurrentSkin(ProfileSlotCatalog slots, string slotId, int category, int type)
        {
            OfflineHomeSkinSelection selection = OfflineHomeIncomeSession.ReadSkinSelections(slots, slotId)
                .FirstOrDefault(value => value.Category == category && (value.Type == type
                    || (value.Type < 0 && SkinType(category, value.SkinItemId) == type)));
            if (selection != null) return selection.SkinItemId;
            return DefaultSkin(category, type);
        }

        public bool EquipSkin(ProfileSlotCatalog slots, string slotId, int category, int type,
            int skinItemId, Func<int, long> itemCount, string receipt)
        {
            if (string.IsNullOrWhiteSpace(receipt) || type < 0 || type > 32 || skinItemId <= 0) return false;
            bool valid;
            bool isDefault;
            switch (category)
            {
                case 0:
                    HomeFurnitureSkinRecord furniture = rules.Data.furnitureSkins
                        .FirstOrDefault(value => value.skinItemId == skinItemId && value.furnitureType == type);
                    valid = furniture != null;
                    isDefault = furniture != null && furniture.isDefault;
                    break;
                case 1:
                    HomeThemeSkinRecord theme = rules.Data.themeSkins
                        .FirstOrDefault(value => value.skinItemId == skinItemId && value.themeType == type);
                    valid = theme != null;
                    isDefault = theme != null && theme.isDefault;
                    break;
                case 2:
                    HomeEnvironmentSkinRecord environment = rules.Data.environmentSkins
                        .FirstOrDefault(value => value.skinItemId == skinItemId && value.environmentType == type);
                    valid = environment != null;
                    isDefault = environment != null && environment.isDefault;
                    break;
                default:
                    return false;
            }
            if (!valid || (!isDefault && (itemCount == null || itemCount(skinItemId) <= 0))) return false;
            return OfflineHomeIncomeSession.SaveSkinSelection(slots, slotId, category, type,
                skinItemId, receipt);
        }

        private int SkinType(int category, int skinItemId)
        {
            return category switch
            {
                0 => rules.Data.furnitureSkins.FirstOrDefault(value => value.skinItemId == skinItemId)?.furnitureType ?? -1,
                1 => rules.Data.themeSkins.FirstOrDefault(value => value.skinItemId == skinItemId)?.themeType ?? -1,
                2 => rules.Data.environmentSkins.FirstOrDefault(value => value.skinItemId == skinItemId)?.environmentType ?? -1,
                _ => -1
            };
        }

        private int DefaultSkin(int category, int type)
        {
            return category switch
            {
                0 => rules.Data.furnitureSkins.FirstOrDefault(value => value.isDefault && value.furnitureType == type)?.skinItemId ?? 0,
                1 => rules.Data.themeSkins.FirstOrDefault(value => value.isDefault && value.themeType == type)?.skinItemId ?? 0,
                2 => rules.Data.environmentSkins.FirstOrDefault(value => value.isDefault && value.environmentType == type)?.skinItemId ?? 0,
                _ => 0
            };
        }
    }
}
