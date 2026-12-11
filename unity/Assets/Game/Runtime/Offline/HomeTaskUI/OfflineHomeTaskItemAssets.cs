using System;
using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Zjcs.Offline.ProfessionUI;

namespace Zjcs.Offline.HomeTaskUI
{
    public sealed class OfflineHomeTaskItemAssets : ScriptableObject
    {
        public TextAsset Data;
        public OfflineProfessionImageCatalog Images;
        public GameObject DefaultPrefab, PiecePrefab;
        public ItemIconConfig IconConfig;
        public ItemIconAttachmentConfig AttachmentConfig;
        Dictionary<int, Info> items;
        Dictionary<int, int> pieceCounts;
        Dictionary<string, string> words;
        HashSet<int> ignored;
        int experienceId, pieceType;

        public static OfflineHomeTaskItemAssets LoadDefault()
        {
            var result = Resources.Load<OfflineHomeTaskItemAssets>("Home/OfflineHomeTaskItemAssets");
            if (!result || !result.Data || !result.Images || !result.DefaultPrefab || !result.PiecePrefab
                || !result.IconConfig || !result.AttachmentConfig)
                throw new InvalidOperationException("Original task item assets are unbound.");
            result.Load();
            return result;
        }
        public IEnumerable<int> ItemIds { get { Load(); return items.Keys; } }
        public IProfessionItemInfo Item(int id) { Load(); return items[id]; }
        public GameObject Prefab(int id) { Load(); return items[id].Type == pieceType ? PiecePrefab : DefaultPrefab; }
        public string Text(string key) { Load(); return words.TryGetValue(key, out var value) ? value : key; }
        public bool ContainsText(string key) { Load(); return words.ContainsKey(key); }
        public int? PieceMergeCount(int id) { Load(); return pieceCounts.TryGetValue(id, out int count) ? count : (int?)null; }
        public bool CanMergeItemPiece(int id, Func<int, long> inventory)
        {
            if (inventory == null) throw new ArgumentNullException(nameof(inventory));
            var required = PieceMergeCount(id);
            return required.HasValue && inventory(id) >= required.Value;
        }
        // Original reward comparer: designated experience, currency, quality,
        // then ascending class ID. Excluded award IDs are presentation filters.
        public IEnumerable<KeyValuePair<int, long>> SortRewards(IReadOnlyDictionary<int, long> counts, int ignoredAwardId = -1)
        {
            Load();
            if (counts == null) throw new ArgumentNullException(nameof(counts));
            return counts.Where(row => !ignored.Contains(row.Key) && row.Key != ignoredAwardId)
                .OrderByDescending(row => row.Key == experienceId ? 2 : items[row.Key].Type == 1 ? 1 : 0)
                .ThenByDescending(row => items[row.Key].Quality).ThenBy(row => row.Key).ToArray();
        }
        void Load()
        {
            if (items != null) return;
            var data = JObject.Parse(Data.text);
            if (string.IsNullOrEmpty((string)data["manifest"])) throw new FormatException("Unexpected original task item source.");
            var manager = data["iconManager"];
            if (manager["IdList"].Any() || !manager["SelectedSpecialTypes"].Values<int>().SequenceEqual(new[] { 334 }))
                throw new NotSupportedException("Review expanded native task item prefab selection.");
            pieceType = (int)manager["SelectedSpecialTypes"][0];
            pieceCounts = data["pieceMerge"].ToDictionary(row => (int)row["Id"], row => (int)row["PieceMergeCount"]);
            words = ((JObject)data["texts"]).Properties().ToDictionary(row => row.Name, row => (string)row.Value);
            ignored = new HashSet<int>(data["settings"]["IgnoreShowAwardId"].Values<int>());
            experienceId = (int)data["settings"]["PlayerExpItemId"];
            var parsed = data["items"].ToDictionary(row => (int)row["ClassId"], row => new Info((JObject)row));
            if (parsed.Values.Any(row => string.IsNullOrEmpty(row.Icon) || !string.IsNullOrEmpty(row.IconEffect)))
                throw new NotSupportedException("Bind newly applicable task item icon overrides or effects.");
            items = parsed;
        }
        sealed class Info : IProfessionItemInfo
        {
            readonly JObject row;
            public Info(JObject row) { this.row = row; }
            public int ClassId => (int)row["ClassId"];
            public int Type => (int)row["ItemType"];
            public string Icon => (string)row["RawIcon"];
            public string IconEffect => (string)row["IconEffect"];
            public Quality Quality => (Quality)(int)row["Quality"];
            public bool CanOverlap => (bool)row["CanOverlap"];
            public object GetFakeIcon() => null;
        }
    }
}
