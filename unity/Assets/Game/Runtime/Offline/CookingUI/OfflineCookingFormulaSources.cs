using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Official.ItemDetailUI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.CookingUI
{
    public sealed class OfflineCookingFormulaSources
    {
        [Serializable] public sealed class Source { public int Type, BlockCondition; public string Parameter; }
        [Serializable] private sealed class Record { public int ItemId; public Source[] Rows; }
        [Serializable] private sealed class Data { public string Manifest; public Record[] Sources; }
        private readonly Dictionary<int, Source[]> sources;
        public OfflineCookingFormulaSources(string json)
        {
            var data = JsonUtility.FromJson<Data>(json);
            if (data == null || string.IsNullOrEmpty(data.Manifest) || data.Sources == null
                || data.Sources.Any(row => row == null || row.Rows == null
                    || row.Rows.Any(source => source == null || source.Type != (int)ItemSourceType.DelegateTask)))
                throw new InvalidOperationException("Bind the complete current original formula sources.");
            sources = data.Sources.ToDictionary(row => row.ItemId, row => row.Rows);
        }
        public static OfflineCookingFormulaSources LoadDefault() => new OfflineCookingFormulaSources(
            Resources.Load<TextAsset>("Cooking/cooking-formula-sources-current")?.text
                ?? throw new InvalidOperationException("Original formula sources are unavailable."));
        public IReadOnlyList<Source> Get(int id) => sources.TryGetValue(id, out var rows) ? rows
            : throw new InvalidOperationException("Original formula source closure is absent: " + id);
    }
}
