using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.CookingUI
{
    [Serializable] public sealed class CookingDetailItemMetadata
    {
        public int Id;
        public string NameKey, DescriptionKey, FunctionDescriptionKey, TypeKey;
        public bool ShowUseDetail, ShowPlayerItemCount, CanSplit, IsAuctionable, IsCountLimit, HasOutputAdditionGroup;
        public long MaxCount;
    }
    public sealed class OfflineCookingDetailConfiguration : IProfessionRuleTipData
    {
        [Serializable] private sealed class Scope { public int Id, EntryId; }
        [Serializable] private sealed class Entry { public int Id; }
        [Serializable] private sealed class Rule { public string RuleKey; public int Order; }
        [Serializable] private sealed class Text { public string Key, Value; }
        [Serializable] private sealed class Data
        {
            public string Manifest;
            public int CookingBuffCommonEntryId;
            public CookingDetailItemMetadata[] Items;
            public Scope[] Scopes;
            public Entry[] Entries;
            public Rule[] Rules;
            public Text[] Texts;
        }
        private readonly Dictionary<int, CookingDetailItemMetadata> items;
        private readonly Dictionary<int, int> scopes;
        private readonly HashSet<int> entries;
        private readonly Dictionary<string, string> titles;
        private readonly Dictionary<string, IReadOnlyList<string>> tips;
        public int CookingBuffCommonEntryId { get; }
        public IReadOnlyDictionary<string, string> Texts { get; }
        private OfflineCookingDetailConfiguration(Data data)
        {
            if (data == null || string.IsNullOrEmpty(data.Manifest) || data.Items == null || data.Scopes == null
                || data.Entries == null || data.Rules == null || data.Texts == null)
                throw new InvalidOperationException("Bind current original cooking detail metadata.");
            CookingBuffCommonEntryId = data.CookingBuffCommonEntryId;
            items = data.Items.ToDictionary(row => row.Id);
            scopes = data.Scopes.ToDictionary(row => row.Id, row => row.EntryId);
            entries = new HashSet<int>(data.Entries.Select(row => row.Id));
            Texts = data.Texts.ToDictionary(row => row.Key, row => row.Value);
            titles = data.Rules.Where(row => row.Order == 0).ToDictionary(row => row.RuleKey, row => "rule_tip_" + row.RuleKey + "_0");
            tips = data.Rules.Where(row => row.Order != 0).GroupBy(row => row.RuleKey).ToDictionary(group => group.Key,
                group => (IReadOnlyList<string>)group.OrderBy(row => row.Order).Select(row => "rule_tip_" + row.RuleKey + "_" + row.Order).ToArray());
            RequireEntry(CookingBuffCommonEntryId);
            foreach (int id in scopes.Values) RequireEntry(id);
        }
        public static OfflineCookingDetailConfiguration LoadDefault()
            => Load(Resources.Load<TextAsset>("Cooking/cooking-detail-current")?.text
                ?? throw new InvalidOperationException("Original cooking detail metadata is unavailable."));
        public static TextAsset LoadPropertyConfiguration() => Resources.Load<TextAsset>("Cooking/cooking-property-ui-current")
            ?? throw new InvalidOperationException("Original cooking property presentation definitions are unavailable.");
        public static OfflineCookingDetailConfiguration Load(string json)
            => new OfflineCookingDetailConfiguration(JsonUtility.FromJson<Data>(json));
        public CookingDetailItemMetadata Item(int id) => items.TryGetValue(id, out var row) ? row
            : throw new InvalidOperationException("Original cooking item detail is unavailable: " + id);
        public int ScopeEntryId(int id) => scopes[id];
        public void RequireEntry(int id) { if (!entries.Contains(id)) throw new InvalidOperationException("Original cooking entry is unavailable: " + id); }
        public string GetTitleKey(string key) => titles[key];
        public IReadOnlyList<string> GetTipsKey(string key) => tips[key];
    }
}
