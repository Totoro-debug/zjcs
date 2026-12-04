using System;
using System.Collections;
using System.Collections.Generic;
using System.Reflection;
using UnityEditor;
using UnityEngine;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Presentation.World;

public static class StoryNearestEntityRuntimeValidation
{
    const BindingFlags Private = BindingFlags.Instance | BindingFlags.NonPublic;
    static object Read(object value, string name) => NativeMap14SharedPrefabs.Get(value, name);
    static void Set(object value, string name, object data) => value.GetType().GetField(name, Private).SetValue(value, data);
    static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); }
    public static void Run()
    {
        GameObject root = null;
        try
        {
            root = new GameObject("Original island nearest-stage query"); root.SetActive(false);
            var runtime = root.AddComponent<OfficialMainlineMapRuntime>();
            typeof(OfficialMainlineMapRuntime).GetMethod("InitializeModules", Private).Invoke(runtime, null);
            var view = root.AddComponent<OfficialMap10EntityView>();
            Set(runtime, "entityView", view); Set(runtime, "avatar", root);
            var catalog = Resources.Load<NativeMap14SharedAssemblyCatalog>("Map14/Native/shared-assembly-catalog");
            using (var world = new MainlineSharedWorld(catalog, 10, 20))
            {
                var load = world.LoadClient(_ => 1);
                while (load.MoveNext()) { }
                (load as IDisposable)?.Dispose();
                Set(runtime, "mainlineSharedWorld", world);
                object Component(object entity, string name) => entity.GetType().GetMethod("GetComponent", new[] { typeof(Type) })
                    .Invoke(entity, new object[] { world.Assemblies.CommonType(name) });
                var entities = (IDictionary)Read(world.Root.Container, "EntityDict");
                var hostEntities = (IDictionary)typeof(OfficialMainlineMapRuntime).GetField("mapEntities", Private).GetValue(runtime);
                var displays = (IDictionary)typeof(OfficialMap10EntityView).GetField("entityObjects", Private).GetValue(view);
                var recordType = typeof(OfficialMainlineMapRuntime).GetNestedType("Map10RuntimeEntity", BindingFlags.NonPublic);
                foreach (DictionaryEntry pair in entities)
                {
                    int id = world.GetPlacementId(Read(pair.Value, "Id"));
                    if (id <= 0) continue;
                    hostEntities.Add(id, JsonUtility.FromJson("{\"PlacementId\":" + id + "}", recordType));
                    var display = new GameObject("Display identity " + id); display.transform.SetParent(root.transform);
                    displays.Add(id, display);
                }
                Require(displays.Count > 50, "Original island placements are loaded for the query");
                object navigation = typeof(OfficialMainlineMapRuntime).GetField("navigation", Private).GetValue(runtime);
                navigation.GetType().GetField("currentGrid").SetValue(navigation, new Zjcs.Offline.World.MapGridPoint(23, 22));
                var parser = world.Configuration.Manager.GetParser(world.Assemblies.CommonType("MapRegionInfoParser"));
                foreach (int kind in new[] { 101, 503 })
                {
                    int expected = 0, distance = int.MaxValue;
                    foreach (DictionaryEntry pair in entities)
                    {
                        object grid = Component(pair.Value, "GridTransformComponent"), stage = Component(pair.Value, "WorldStageComponent");
                        if (grid == null || stage == null || Convert.ToInt32(Read(Read(stage, "Info"), "StageWorldType")) != kind) continue;
                        object pos = Read(grid, "Pos");
                        int area = (int)world.Data.Navigation.GetType().GetMethod("GridToArea").Invoke(world.Data.Navigation, new[] { pos });
                        if ((int)parser.GetType().GetMethod("AreaToRegion").Invoke(parser, new object[] { 10, area }) != 0) continue;
                        int id = world.GetPlacementId(Read(pair.Value, "Id")); if (!displays.Contains(id)) continue;
                        int d = Math.Abs((int)Read(pos, "X") - 23) + Math.Abs((int)Read(pos, "Y") - 22);
                        if (d < distance) { distance = d; expected = id; }
                    }
                    Require(expected > 0, "Original first-region stage candidate " + kind);
                    foreach (int status in new[] { 0, 1, 2 })
                    {
                        var node = new Map10RuntimeStoryNode { type = "GetNearestEntityNode", sourceJson =
                            "{\"MapClassId\":10,\"RegionId\":0,\"EntityType\":" + kind + ",\"EntityRegionStatus\":" + status + "}" };
                        var result = typeof(OfficialMainlineMapRuntime).GetMethod("ResolveStoryEntityReference", Private)
                            .Invoke(runtime, new object[] { null, node });
                        Require(result != null && (int)Read(result, "PlacementId") == expected,
                            "Production query resolves the original nearest placement without a region-status filter");
                    }
                }
                displays.Clear();
                var missing = new Map10RuntimeStoryNode { type = "GetNearestEntityNode", sourceJson = "{\"MapClassId\":10,\"RegionId\":0,\"EntityType\":101}" };
                Require(typeof(OfficialMainlineMapRuntime).GetMethod("ResolveStoryEntityReference", Private).Invoke(runtime, new object[] { null, missing }) == null,
                    "Original entities without local displays are excluded");
                Set(runtime, "mainlineSharedWorld", null);
            }
            Debug.Log("STORY_NEAREST_ENTITY_RUNTIME_PASSED"); EditorApplication.Exit(0);
        }
        catch (Exception error) { Debug.LogException(error); EditorApplication.Exit(1); }
        finally { if (root) UnityEngine.Object.DestroyImmediate(root); }
    }
}
