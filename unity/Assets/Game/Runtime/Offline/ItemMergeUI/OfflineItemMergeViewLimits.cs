using System;
using System.Collections.Generic;
using System.Linq;
using Zjcs.Offline.HomeUI;
using Zjcs.Offline.Progression;
using Zjcs.Official.HomeConditions;
using Zjcs.Official.ItemMerge;
using Zjcs.Official.ItemMergeUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using LimitText = Zjcs.Official.ItemMergeUI.ItemMergeViewText;

namespace Zjcs.Offline.ItemMergeUI
{
    public interface IItemMergeHomeInventory : IItemMergeInventory
    {
        IHomeConditionPlayer Conditions { get; }
    }

    // Original function-limit tuple lookup, client CompositeOr description flow
    // and the consumed LanguageUtils condition text branches. All predicates
    // remain in the shared home rules; the scene supplies its actual projection.
    public sealed class OfflineItemMergeViewLimits
    {
        private readonly OfflineHomeFunctionLimits functions;
        private readonly Dictionary<int, Dictionary<string, object>> rows;
        private readonly Func<OfflineMainlineSave, IHomeConditionPlayer> project;
        private readonly Action<string> unsupported;
        private readonly int functionType;

        public OfflineItemMergeViewLimits(OfficialCurrentHomeRuleAssetCatalog configuration,
            OfflineHomeFunctionLimits functions, int functionType,
            Func<OfflineMainlineSave, IHomeConditionPlayer> project, Action<string> unsupported)
        {
            this.functions = functions ?? throw new ArgumentNullException(nameof(functions));
            this.project = project ?? throw new ArgumentNullException(nameof(project));
            this.unsupported = unsupported ?? throw new ArgumentNullException(nameof(unsupported));
            this.functionType = functionType;
            rows = (configuration ?? throw new ArgumentNullException(nameof(configuration))).Rows("conditions")
                .ToDictionary(row => Convert.ToInt32(row["ClassId"]), row => (Dictionary<string, object>)row["Condition"]);
        }

        public bool IsLimited(IItemMergeHomeInventory inventory, int itemId)
            => functions.IsLimited(inventory.Conditions, functionType, itemId);
        public bool IsTransactionLimited(OfflineMainlineSave save, int itemId)
        {
            var player = project(save);
            return functions.IsLimited(player, functionType) || functions.IsLimited(player, functionType, itemId);
        }
        public IItemMergeViewLimit GetLimit(int itemId)
        {
            var node = functions.GetCondition(functionType, itemId);
            return node == null ? null : new Limit(this, node);
        }

        private bool IsMet(Dictionary<string, object> node, IItemMergeInventory inventory)
            => functions.IsMet(node, (inventory as IItemMergeHomeInventory
                ?? throw new InvalidOperationException("Bind the actual merge inventory's home condition projection.")).Conditions);

        private LimitText GetText(Dictionary<string, object> node)
        {
            switch ((string)node["_type"]) {
                case "LevelCondition": return new LimitText("function_limit_level", Convert.ToInt32(node["Level"]));
                case "SubRankCondition": return new LimitText("function_limit_subrank", new CultureTextArg(
                    "SubRank." + (HomeConditionRules.SubRank)Convert.ToInt32(node["SubRank"])));
                case "MapUnlockCondition": return new LimitText("function_limit_mapUnlock", new CultureTextArg(
                    "Mainland_" + Convert.ToInt32(node["MapClassId"])));
                case "AlwaysCondition": return new LimitText("function_limit_always");
                default:
                    string type = (string)node["_type"];
                    unsupported("unsupport type : " + type.Substring(0, type.Length - "Condition".Length));
                    return new LimitText("");
            }
        }

        private bool TryDescribe(Dictionary<string, object> node, IItemMergeInventory inventory, out LimitText text)
        {
            text = default;
            if ((string)node["_type"] != "CompositeOrCondition") return false;
            if (IsMet(node, inventory)) return false;
            // The original client examines only the first child, including the
            // early false return when that child's own describable declines.
            foreach (var id in (List<object>)node["Ids"]) {
                var child = rows[Convert.ToInt32(id)];
                if (IsMet(child, inventory)) return false;
                if ((string)child["_type"] == "CompositeOrCondition") return TryDescribe(child, inventory, out text);
                text = GetText(child);
                return true;
            }
            return false;
        }

        private sealed class Limit : IItemMergeViewLimit
        {
            private readonly OfflineItemMergeViewLimits owner;
            private readonly Dictionary<string, object> node;
            public Limit(OfflineItemMergeViewLimits owner, Dictionary<string, object> node) { this.owner = owner; this.node = node; }
            public bool IsMet(IItemMergeInventory player) => owner.IsMet(node, player);
            public LimitText GetLimitText() => owner.GetText(node);
            public bool TryGetLimitDescribable(IItemMergeInventory player, out LimitText text) => owner.TryDescribe(node, player, out text);
        }
    }
}
