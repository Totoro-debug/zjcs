using System;
using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Official.TreasureTaskRules;

namespace Zjcs.Offline.Progression
{
    // Read-only original cumulative queries. Ownership and durable updates belong to the save transaction.
    public sealed class OfflineTreasureTaskCatalog
    {
        private readonly Dictionary<int, TreasureDataBase> queries = new Dictionary<int, TreasureDataBase>();
        public string Manifest { get; }
        public IReadOnlyList<int> ClassIds { get; }
        public IReadOnlyList<int> TaskClassIds { get; }

        public static OfflineTreasureTaskCatalog LoadDefault()
        {
            var asset = Resources.Load<TextAsset>("Treasure/treasure-task-data");
            if (!asset) throw new InvalidOperationException("Original treasure task configuration is absent.");
            return Parse(asset.text);
        }

        public static OfflineTreasureTaskCatalog Parse(string json)
        {
            var payload = JObject.Parse(json);
            if (!(payload["Treasures"] is JArray rows) || !(payload["Forest"] is JArray forest)
                || string.IsNullOrEmpty(payload.Value<string>("Manifest")))
                throw new FormatException("Invalid original treasure task configuration.");
            return new OfflineTreasureTaskCatalog(payload.Value<string>("Manifest"), rows,
                new WorldStageTypeForestInfoParser(forest.ToObject<WorldStageTypeForestInfo[]>()));
        }

        private OfflineTreasureTaskCatalog(string manifest, JArray rows, WorldStageTypeForestInfoParser forest)
        {
            Manifest = manifest;
            foreach (var row in rows)
            {
                int id = row.Value<int>("ClassId");
                if (id <= 0) throw new FormatException("Invalid treasure identity.");
                var data = row["Data"];
                TreasureDataBase query = null;
                if (data != null && data.Type != JTokenType.Null)
                {
                    switch (data.Value<string>("_type"))
                    {
                        case "TreasureData": query = new TreasureData(); break;
                        case "TreasureDataEquipSplitTimes": query = new TreasureDataEquipSplitTimes(); break;
                        case "TreasureDataEquipLevel": query = new TreasureDataEquipLevel(); break;
                        case "TreasureDataCostItem": query = new TreasureDataCostItem(); break;
                        case "TreasureDataGameEndResult": query = new TreasureDataGameEndResult(); break;
                        case "TreasureDataBattleStatus": query = new TreasureDataBattleStatus(); break;
                        case "TreasureDataMapExploreData": query = new TreasureDataMapExploreData(); break;
                        case "TreasureDataGameDestroyMonsterKind": query = new TreasureDataGameDestroyMonsterKind(); break;
                        case "TreasureDataTaskCompleteTimes": query = new TreasureDataTaskCompleteTimes(); break;
                        case "TreasureDataGetItem": query = new TreasureDataGetItem(); break;
                        default: throw new FormatException("Unbound original treasure task: " + data.Value<string>("_type"));
                    }
                    JsonConvert.PopulateObject(data.ToString(Formatting.None), query);
                    query.WorldStages = forest;
                }
                queries.Add(id, query);
            }
            ClassIds = Array.AsReadOnly(queries.Keys.ToArray());
            TaskClassIds = Array.AsReadOnly(queries.Where(pair => pair.Value != null).Select(pair => pair.Key).ToArray());
        }

        // A known treasure with no original task data returns null, matching the native preview provider.
        public long? GetCurrentCount(int classId, ITreasureTaskPlayer player)
        {
            if (player == null) throw new ArgumentNullException(nameof(player));
            if (!queries.TryGetValue(classId, out var query))
                throw new KeyNotFoundException("Unknown original treasure: " + classId);
            return query?.GetCurrentCount(player);
        }
    }
}
