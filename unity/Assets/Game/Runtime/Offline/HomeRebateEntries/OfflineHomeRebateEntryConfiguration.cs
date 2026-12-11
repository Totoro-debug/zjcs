using System;
using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Official.HomeFunctionMenuUI;

namespace Zjcs.Offline.HomeRebateEntries
{
    public sealed class OfflineHomeRebateEntryConfiguration
    {
        public sealed class Entry
        {
            public ActivityEntryType Type { get; internal set; }
            public int Id { get; internal set; }
            public int Order { get; internal set; }
            public int Category { get; internal set; }
            public string PrefabPath { get; internal set; }
            public bool IsShow { get; internal set; }
            public bool HasBanner { get; internal set; }
            public IReadOnlyList<int> PersonalConditionIds { get; internal set; }
        }
        public IReadOnlyList<Entry> Entries { get; }
        public OfflineHomeRebateEntryConfiguration(TextAsset data = null)
        {
            data = data ? data : Resources.Load<TextAsset>("HomeAirship/Rebate/rebate-entry-config");
            if (!data) throw new InvalidOperationException("Original rebate entry configuration is unavailable.");
            var value = JObject.Parse(data.text);
            if (string.IsNullOrEmpty((string)value["manifest"])) throw new InvalidOperationException("Use the fixed original rebate entry configuration.");
            var entries = value["Entries"].Select(row => new Entry {
                Type = (ActivityEntryType)(int)row["ActivityType"], Id = (int)row["Id"], Order = (int)row["Order"],
                Category = (int)row["ActivityCategoryType"], PrefabPath = (string)row["EntryPrefabPath"],
                IsShow = (bool)row["IsShow"], HasBanner = (bool)row["HasBanner"],
                PersonalConditionIds = Array.AsReadOnly(row["PersonalConditionIds"].Values<int>().ToArray()) }).OrderBy(row => row.Order).ToArray();
            if (entries.Length != 2 || entries.Any(row => row.Id != 0 || row.PersonalConditionIds.Count == 0 || string.IsNullOrEmpty(row.PrefabPath))
                || entries.Select(row => row.Type).Distinct().Count() != 2
                || !entries.Any(row => row.Type == ActivityEntryType.TopUpRebate) || !entries.Any(row => row.Type == ActivityEntryType.PayRebate))
                throw new InvalidOperationException("Bind both original rebate entry records.");
            Entries = Array.AsReadOnly(entries);
        }
    }
}
