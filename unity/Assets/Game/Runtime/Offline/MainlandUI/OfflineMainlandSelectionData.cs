using System;
using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Offline.Home;

namespace Zjcs.Offline.MainlandUI
{
    public sealed class OfflineMainlandSelectionData
    {
        public sealed class World
        {
            public readonly int ClassId, Type, Order, DefaultEntryId, MapGroupId, MapTagId;
            public readonly bool GmOnly, ShowNewOnMapUI;
            public readonly HomeConditionNode AccessibleCondition;
            internal World(JObject row)
            {
                MapGroupId = (int)row["MapGroupId"]; MapTagId = (int)row["MapTagId"];
                ClassId = (int)row["ClassId"]; Type = (int)row["Type"]; Order = (int)row["Order"];
                DefaultEntryId = (int)row["DefEntryId"]; GmOnly = (bool)row["GmOnly"]; ShowNewOnMapUI = (bool)row["ShowNewOnMapUI"];
                AccessibleCondition = row["AccessibleCondition"]?.Type == JTokenType.Null ? null
                    : row["AccessibleCondition"]?.ToObject<HomeConditionNode>();
            }
        }
        private readonly Dictionary<int, World> worlds;
        public IEnumerable<World> Worlds => worlds.Values;
        public JObject[] AloneWorlds { get; }
        public JObject[] MapInfos { get; }
        public JObject[] GalaxyAchievementKeys { get; }
        public JObject[] MapProgressAchievements { get; }
        private readonly Dictionary<int, float> focusScales;
        public readonly int DefaultMapClassId, DefaultMapOrder, FoodId;
        public readonly string FoodIcon, FoodAssetPath;
        public readonly bool FoodHasAutoIncrease;
        public readonly float MaximumMapScale;
        public IReadOnlyList<int> InitialMapRegions { get; }
        public OfflineMainlandSelectionData(TextAsset asset)
        {
            if (!asset) throw new ArgumentNullException(nameof(asset));
            var data = JObject.Parse(asset.text);
            if (string.IsNullOrEmpty((string)data["Manifest"])) throw new InvalidOperationException("Use the fixed mainland UI configuration.");
            FoodHasAutoIncrease = (bool)data["FoodHasAutoIncrease"];
            FoodAssetPath = (string)data["FoodAssetPath"];
            FoodId = (int)data["FoodId"]; FoodIcon = (string)data["FoodIcon"];
            MapInfos = ((JArray)data["MapInfos"]).OfType<JObject>().ToArray();
            GalaxyAchievementKeys = ((JArray)data["GalaxyAchievementKeys"]).OfType<JObject>().ToArray();
            AloneWorlds = ((JArray)data["AloneWorlds"]).OfType<JObject>().ToArray();
            MapProgressAchievements = ((JArray)data["MapProgressAchievements"]).OfType<JObject>().ToArray();
            worlds = ((JArray)data["Worlds"]).OfType<JObject>().Select(row => new World(row)).ToDictionary(row => row.ClassId);
            DefaultMapClassId = (int)data["DefaultMapClassId"]; DefaultMapOrder = (int)data["DefaultMapOrder"];
            MaximumMapScale = (float)data["MapSelectUI"]["MaxMapScale"];
            focusScales = ((JObject)data["MapSelectUI"]["IslandFocusScale"]).Properties()
                .ToDictionary(row => int.Parse(row.Name, System.Globalization.CultureInfo.InvariantCulture), row => (float)row.Value);
            InitialMapRegions = ((JArray)data["InitialMapRegions"]).Select(value => (int)value).ToArray();
            if (DefaultMapClassId != 10 || !InitialMapRegions.SequenceEqual(new[] { 0, 1, 2, 3, 4 }))
                throw new InvalidOperationException("Review the confirmed initial-island bootstrap before changing map configuration.");
        }
        public World GetWorld(int id) => worlds.TryGetValue(id, out var row) ? row
            : throw new KeyNotFoundException("Original mainland map definition is unavailable: " + id);
        public bool TryGetNormalWorldOrder(int id, out int order)
        {
            if (worlds.TryGetValue(id, out var row) && row.Type == 0) { order = row.Order; return true; }
            order = 0; return false;
        }
        public bool TryGetIslandFocusScale(int id, out float scale) => focusScales.TryGetValue(id, out scale);
        public static string MapNameKey(int id) => "Mainland_" + id;
        public static OfflineMainlandSelectionData LoadDefault() => new OfflineMainlandSelectionData(Resources.Load<TextAsset>("Mainland/selection-data"));
    }
}
