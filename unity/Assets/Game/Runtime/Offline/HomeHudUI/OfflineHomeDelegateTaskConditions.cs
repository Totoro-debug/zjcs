using System;
using System.Collections.Generic;
using Newtonsoft.Json.Linq;

namespace Zjcs.Offline.HomeHudUI
{
    public sealed class OfflineHomeDelegateTaskConditionContext
    {
        public Func<int> Level;
        public Func<int, long> ItemCount;
        public Func<int, int> NpcFriendshipLevel;
        public Func<int, int, bool> RegionActive;
        public Func<int, bool> CanGetItem;
        public Func<int, bool> CanFightMonster;
    }

    // Acquisition only. Per-instance monster progress and hand-in inventory
    // transactions belong to the task session, not this read-only projection.
    public sealed class OfflineHomeDelegateTaskConditions
    {
        readonly OfflineHomeDelegateTaskData data;
        readonly OfflineHomeDelegateTaskConditionContext context;

        public OfflineHomeDelegateTaskConditions(OfflineHomeDelegateTaskData data,
            OfflineHomeDelegateTaskConditionContext context)
        {
            this.data = data ?? throw new ArgumentNullException(nameof(data));
            this.context = context ?? throw new ArgumentNullException(nameof(context));
        }

        public bool IsMet(JObject condition) => Evaluate(condition, new HashSet<int>());

        bool Evaluate(JObject row, HashSet<int> visiting)
        {
            if (row == null) return true;
            string type = (string)row["_type"];
            switch (type) {
                case "NoneCondition": return true;
                case "CompositeAndCondition":
                    foreach (var raw in (JArray)row["Ids"])
                        if (!EvaluateReference((int)raw, visiting)) return false;
                    return true;
                case "CompositeOrCondition":
                    foreach (var raw in (JArray)row["Ids"])
                        if (EvaluateReference((int)raw, visiting)) return true;
                    return false;
                case "LevelCondition":
                    return Compare(Require(context.Level, type)(), (string)row["Op"], (int)row["Level"]);
                case "HasItemCondition":
                    return Compare(Require(context.ItemCount, type)((int)row["ClassId"]), (string)row["Op"], (long)row["Count"]);
                case "NpcFriendshipLevelCondition": {
                    int current = Require(context.NpcFriendshipLevel, type)((int)row["NpcClassId"]);
                    return (bool)row["IsReverse"] ? current < (int)row["FriendshipLevel"] : current >= (int)row["FriendshipLevel"];
                }
                case "MapRegionActivedCondition":
                    return Require(context.RegionActive, type)((int)row["MapClassId"], (int)row["Region"]);
                case "CanGetItemsCondition":
                    foreach (var id in (JArray)row["ClassIds"])
                        if (!Require(context.CanGetItem, type)((int)id)) return false;
                    return true;
                case "CanFightMonsterCondition":
                    foreach (var id in (JArray)row["MonsterIds"])
                        if (!Require(context.CanFightMonster, type)((int)id)) return false;
                    return true;
                default: throw new NotSupportedException("Original delegate acquisition condition is unbound: " + type);
            }
        }

        bool EvaluateReference(int id, HashSet<int> visiting)
        {
            if (!visiting.Add(id)) throw new FormatException("Cyclic delegate acquisition condition: " + id);
            try { return Evaluate(data.CopyCondition(id), visiting); }
            finally { visiting.Remove(id); }
        }

        static T Require<T>(T value, string type) where T : class
            => value ?? throw new InvalidOperationException("Actual delegate condition owner is unbound: " + type);

        static bool Compare(long left, string op, long right)
        {
            switch (op) {
                case ">": return left > right;
                case "<": return left < right;
                case "=": return left == right;
                case "<=": return left <= right;
                case "!=": return left != right;
                default: return left >= right;
            }
        }
    }
}
