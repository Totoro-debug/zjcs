using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Official.World;
using Zjcs.Offline.World.MainlineMiniMap;

public static class CurrentMinimapConfigurationValidation
{
    private const string Pending = "CurrentMinimapConfigurationValidation.Pending";
    private static int errors;
    private static string Work => Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
    [InitializeOnLoadMethod] private static void Resume()
    {
        EditorApplication.playModeStateChanged -= StateChanged;
        EditorApplication.playModeStateChanged += StateChanged;
        Application.logMessageReceived -= Observe;
        Application.logMessageReceived += Observe;
    }
    public static void Run()
    {
        Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION", "1");
        errors = 0;
        SessionState.SetBool(Pending, true);
        Resume();
        EditorApplication.EnterPlaymode();
    }
    private static void Require(bool condition, string message)
    { if (!condition) throw new InvalidDataException(message); }
    private static void Observe(string message, string stack, LogType type)
    { if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) errors++; }
    private static void StateChanged(PlayModeStateChange state)
    {
        if (state != PlayModeStateChange.EnteredPlayMode || !SessionState.GetBool(Pending, false)) return;
        SessionState.SetBool(Pending, false);
        try
        {
            Require(Application.isPlaying, "Production world configuration runs in Play Mode");
            const string root = "Assets/CurrentMinimapConfigurationValidation/";
            var maps = new[] { 10, 11, 12, 13, 14, 16 }.Select(id =>
                JsonUtility.FromJson<OfficialMapDefinition>(File.ReadAllText(root + "Definitions/" + id + ".json"))).ToArray();
            var displays = AssetDatabase.LoadAssetAtPath<TextAsset>("Assets/Game/Resources/MainlineMiniMap/current-region-displays.json");
            var entities = AssetDatabase.LoadAssetAtPath<TextAsset>("Assets/Game/Resources/MainlineMiniMap/current-entity-data.json");
            Require(displays && entities, "Both current configuration TextAssets imported");
            var expected = Newtonsoft.Json.JsonConvert.DeserializeObject<EntityData>(entities.text);
            var displayRows = JsonUtility.FromJson<DisplayData>(displays.text).Displays;
            int nullCount = expected.Areas.Count(row => row.AreaTag == null);
            Require(nullCount == int.Parse(File.ReadAllText(root + "expected-null-tags.txt")) && nullCount > 0,
                "Native expected area rows preserve every pooled null string");
            for (int load = 0; load < 2; load++)
            {
                var world = new MainlineMiniMapWorldData(maps, displays, entities);
                foreach (var area in expected.Areas)
                    Require(world.GetAreaTag(area.MapClassId, area.Area) == area.AreaTag, "Native nullable area tag reaches production query");
                foreach (var tag in expected.EntityTags)
                    Require(world.GetEntityTag(tag.MapClass, tag.LogicId) == tag.Tag, "Native entity tag reaches production query");
                foreach (var transport in expected.Transports)
                {
                    object actual = typeof(MainlineMiniMapWorldData).GetMethod("GetMapTransportTargetInfo").Invoke(world,
                        new object[] { transport.MapClassId, transport.LoEntityId });
                    Require(actual != null, "Current transport target exists");
                    foreach (string field in new[] { "TargetMapClassId", "TargetRegion" })
                        Require((int)actual.GetType().GetField(field).GetValue(actual)
                            == (int)typeof(Transport).GetField(field).GetValue(transport), "Current native transport destination is preserved");
                }
                foreach (var row in displayRows)
                {
                    object actual = typeof(MainlineMiniMapWorldData).GetMethod("GetRegionDisplay").Invoke(world,
                        new object[] { row.MapClassId, row.Region });
                    Require(actual != null, "Current region display exists");
                    foreach (string field in new[] { "CenterOffsetX", "CenterOffsetY", "HighlightScaleX", "HighlightScaleY",
                        "LinePrefabPath", "HighlightPrefabPath", "NameFormat" })
                        Require(Equals(actual.GetType().GetField(field).GetValue(actual), typeof(Display).GetField(field).GetValue(row)),
                            "Native region display value is preserved: " + field);
                }
                Require(world.GetAreaTag(-1, -1) == null, "Unbound map still returns no tag");
            }
            var result = new Result { passed = true, maps = maps.Length, nullTags = nullCount,
                areas = expected.Areas.Length, entityTags = expected.EntityTags.Length,
                transports = expected.Transports.Length, displays = displayRows.Length, reconstructions = 2 };
            Require(errors == 0, "Unity reported configuration runtime errors: " + errors);
            File.WriteAllText(Path.Combine(Work, "current-minimap-configuration-result.json"), JsonUtility.ToJson(result));
            Debug.Log("Current minimap configuration passed: complete six-map loading, nullable tags, displays, transports and reconstruction.");
            EditorApplication.Exit(0);
        }
        catch (Exception error) { Debug.LogException(error); EditorApplication.Exit(1); }
    }
    [Serializable] private sealed class AreaRow { public int MapClassId, Area; public string AreaTag; }
    [Serializable] private sealed class TagRow { public int MapClass, LogicId; public string Tag; }
    [Serializable] private sealed class Transport { public int MapClassId, LoEntityId, TargetMapClassId, TargetRegion; }
    [Serializable] private sealed class EntityData { public AreaRow[] Areas; public TagRow[] EntityTags; public Transport[] Transports; }
    [Serializable] private sealed class DisplayData { public Display[] Displays; }
    [Serializable] private sealed class Display
    {
        public int MapClassId, Region;
        public float CenterOffsetX, CenterOffsetY, HighlightScaleX, HighlightScaleY;
        public string LinePrefabPath, HighlightPrefabPath, NameFormat;
    }
    [Serializable] private sealed class Result
    { public bool passed; public int maps, nullTags, areas, entityTags, transports, displays, reconstructions; }
}
