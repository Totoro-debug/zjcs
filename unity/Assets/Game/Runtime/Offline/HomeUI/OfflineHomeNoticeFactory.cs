using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using Newtonsoft.Json;
using UnityEngine;
using Zjcs.Offline.Home;
using Zjcs.Official.HomeConditionNotices;
using Zjcs.Official.HomeConditions;
using Zjcs.Official.HomeFurniture;
using Zjcs.Official.Partners;
using ConditionType = Zjcs.Official.HomeConditions.HomeConditionRules.ConditionType;
using ItemType = Zjcs.Official.HomeConditions.HomeConditionRules.ItemType;
using Rank = Zjcs.Official.HomeConditions.HomeConditionRules.Rank;
using SubRank = Zjcs.Official.HomeConditions.HomeConditionRules.SubRank;

namespace Zjcs.Offline.HomeUI
{
    // Uses the current condition IDs and real player on every query. Notice
    // selection and presentation remain owned by the original controllers.
    public sealed class OfflineHomeNoticeFactory : IHomeNoticeServices
    {
        readonly HomeConditionRules predicates;
        readonly Dictionary<int, Dictionary<string, object>> rows;
        readonly Func<IHomeConditionPlayer> player;
        readonly Func<DateTime> created, clock;
        readonly Func<int> planesRank;
        readonly Dictionary<string, string> texts;
        public HomeNoticeSettings Settings { get; }

        [Serializable] sealed class TextRow { public string key, value; }
        [Serializable] sealed class Data { public string manifest; public int[] sortOrder; public TextRow[] texts; }

        public OfflineHomeNoticeFactory(OfficialCurrentHomeRuleAssetCatalog configuration,
            PartnerConditionRules partners, Func<IHomeConditionPlayer> player, string noticeConfiguration,
            Func<DateTime> created, Func<DateTime> clock, Func<int> planesRank = null)
        {
            if (configuration == null) throw new ArgumentNullException(nameof(configuration));
            this.player = player ?? throw new ArgumentNullException(nameof(player));
            this.created = created ?? throw new ArgumentNullException(nameof(created));
            this.clock = clock ?? throw new ArgumentNullException(nameof(clock));
            this.planesRank = planesRank;
            predicates = configuration.CreateConditions(partners);
            rows = configuration.Rows("conditions").ToDictionary(row => Convert.ToInt32(row["ClassId"]),
                row => (Dictionary<string, object>)row["Condition"]);
            var data = JsonUtility.FromJson<Data>(noticeConfiguration);
            if (data == null || string.IsNullOrEmpty(data.manifest) || data.sortOrder == null || data.texts == null)
                throw new FormatException("Selected original home notice configuration is unavailable.");
            Settings = new HomeNoticeSettings(data.sortOrder.Select(value => (ConditionType)value));
            texts = data.texts.ToDictionary(row => row.key, row => row.value);
        }

        public IHomeFurnitureConditionNotice Create(HomeConditionNode condition)
            => condition == null ? null : Create(OfficialCurrentHomeRuleAssetCatalog.ParseCondition(
                Newtonsoft.Json.Linq.JObject.Parse(JsonConvert.SerializeObject(condition))));

        public IHomeFurnitureConditionNotice Create(Dictionary<string, object> condition)
            => condition == null ? null : ConditionNoticeFactory.Create(this, new Condition(this, condition));

        public DateTime CreateTime => created();
        public DateTime GetDateTime() => clock();
        public Rank MyPlanesRank => (Rank)(planesRank?.Invoke()
            ?? throw new InvalidOperationException("The actual planes-rank owner is required by this notice."));
        // The original language manager returns the key for untranslated entries.
        public string Text(string key) => texts.TryGetValue(key, out var value) ? value : key;
        public bool TryText(string key, out string text) => texts.TryGetValue(key, out text);
        public string Format(string key, params object[] args) => string.Format(CultureInfo.CurrentCulture, Text(key), args);
        public object CultureTextArg(string key) => new DeferredText(this, key);
        public void ReportFailure(Exception failure) => Debug.LogException(failure);
        public void UnsupportedCondition(ConditionType type) => Debug.Log("不存在指定条件的预告：" + type);

        sealed class DeferredText
        {
            readonly OfflineHomeNoticeFactory owner; readonly string key;
            public DeferredText(OfflineHomeNoticeFactory owner, string key) { this.owner = owner; this.key = key; }
            public override string ToString() => owner.Text(key);
        }

        sealed class Condition : IHomeNoticeCondition
        {
            readonly OfflineHomeNoticeFactory owner;
            readonly Dictionary<string, object> node;
            public Condition(OfflineHomeNoticeFactory owner, Dictionary<string, object> node)
            {
                this.owner = owner; this.node = node;
                string name = (string)node["_type"];
                if (!name.EndsWith("Condition", StringComparison.Ordinal)
                    || !Enum.TryParse(name.Substring(0, name.Length - "Condition".Length), out ConditionType type))
                    throw new NotSupportedException("Original condition type is unavailable: " + name);
                Type = type;
            }
            public ConditionType Type { get; }
            public bool IsComposite => Type == ConditionType.CompositeAnd || Type == ConditionType.CompositeOr;
            public bool IsMet() => owner.predicates.IsMet(node, owner.player());
            public int Day => Number("Day");
            public SubRank SubRank => (SubRank)Number("SubRank");
            public Rank Rank => (Rank)Number("Rank");
            public ItemType ItemType => (ItemType)Number("ItemType");
            int Number(string name) => Convert.ToInt32(node[name], CultureInfo.InvariantCulture);
            public List<IHomeNoticeCondition> GetConditions()
            {
                var result = new List<IHomeNoticeCondition>();
                if (node["Ids"] == null) return result;
                foreach (var id in (List<object>)node["Ids"])
                    result.Add(new Condition(owner, owner.rows[Convert.ToInt32(id)]));
                return result;
            }
            public (long current, long target) GetProgress()
            {
                // Original composite progress is emitted before its selected
                // child's text. Keep that observable callback ordering.
                if (Type == ConditionType.CompositeAnd)
                {
                    int count = 0; var children = GetConditions();
                    for (int i = 0; i < children.Count; i++) if (children[i].IsMet()) count++;
                    return (count, children.Count);
                }
                if (Type == ConditionType.CompositeOr)
                {
                    foreach (var child in GetConditions()) if (child.IsMet()) return (1, 1);
                    return (0, 1);
                }
                if (Type == ConditionType.Level) return (owner.player().BaseLevel, Number("Level"));
                // Other original notice subclasses override UpdateText, so do
                // not manufacture progress for predicates outside this closure.
                throw new NotSupportedException("No notice progress owner for " + Type);
            }
        }
    }
}
