using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using GConfig;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Official.MapTracking;
using Zjcs.Official.World.NativeTerrain.Common;
using Zjcs.Offline.World.NativeMap14SharedEntities;

namespace Zjcs.Offline.World.MapTracking
{
    // Queries the existing unchanged shared parsers and placement manager. The
    // display selector is the same current original selector used by minimap.
    public sealed class SharedMapTrackingFacts : ITrackingFacts
    {
        readonly MainlineSharedWorld world;
        readonly Func<int, int, string, string, string> headPath;
        public readonly JObject Data;
        public SharedMapTrackingFacts(MainlineSharedWorld world, TextAsset data,
            Func<int, int, string, string, string> headPath)
        {
            this.world = world ?? throw new ArgumentNullException(nameof(world));
            this.headPath = headPath ?? throw new ArgumentNullException(nameof(headPath));
            Data = JObject.Parse(data ? data.text : throw new ArgumentNullException(nameof(data)));
            if (string.IsNullOrEmpty((string)Data["Manifest"])) throw new InvalidOperationException("Current original tracking inputs are required.");
            LoadConfiguration();
        }
        void LoadConfiguration()
        {
            var manager = world.Configuration.Manager;
            var previousFactory = GConfig.FileLoader.sFileLoader;
            var previousLoader = manager.FileLoader;
            var previousTransform = manager.PathTransformFunc;
            var paths = new Dictionary<string, string>(StringComparer.Ordinal);
            try
            {
                foreach (var row in Data["Configuration"])
                {
                    string resource = (string)row["Resource"];
                    var input = Resources.Load<TextAsset>(resource);
                    if (!input) throw new InvalidOperationException("Original tracking table is absent: " + resource);
                    NativeMap14SharedAssemblies.Verify(input.bytes, (string)row["Sha256"]);
                    paths.Add((string)row["OriginalPath"], resource + ".bytes");
                }
                GConfig.FileLoader.SetupFileLoader(new DefaultFileLoader());
                manager.Initialize("", false, 0);
                manager.PathTransformFunc = path => paths.TryGetValue(path, out var local) ? local : previousTransform(path);
                foreach (var row in Data["Configuration"])
                {
                    string name = (string)row["Config"];
                    Type type = world.Assemblies.CommonType(name + "Parser");
                    if (manager.GetParser(type) != null) continue;
                    manager.RegisterTypes(new[] { type });
                    var parser = manager.GetParser(type);
                    var attribute = world.Assemblies.CommonType(name).GetCustomAttribute<ConfigAttribute>();
                    var phases = attribute != null ? attribute.LoadPhases : (ParsePhase)(int)row["ParsePhase"];
                    var request = parser.Parse(phases, false);
                    if (request == null) throw new InvalidOperationException("Original tracking load phase was rejected: " + name);
                    manager.Wait(new[] { request });
                    if (!request.Success) throw new InvalidOperationException("Original tracking table failed: " + name);
                    parser.PostParse();
                }
            }
            finally
            {
                GConfig.FileLoader.SetupFileLoader(previousLoader);
                try { manager.Initialize("", false, 0); manager.PathTransformFunc = previousTransform; }
                finally { GConfig.FileLoader.SetupFileLoader(previousFactory); }
            }
        }
        public object Parser(string name) => world.Configuration.Manager.GetParser(world.Assemblies.CommonType(name + "Parser"))
            ?? throw new InvalidOperationException("Original tracking parser is not loaded: " + name);
        public object Singleton(string name)
        {
            Type type = name == "Parsers" ? world.Assemblies.Shared.GetType(name, true) : world.Assemblies.CommonType(name);
            return type.GetField("Instance", BindingFlags.Static | BindingFlags.Public)?.GetValue(null)
                ?? type.GetProperty("Instance", BindingFlags.Static | BindingFlags.Public).GetValue(null);
        }
        public object Placement(int map, int placement) => Call(Singleton("MapRegionEntityInfoManager"), "GetContainerEntityInfo", map, placement);
        public object Component(object entity, string name) => entity.GetType().GetMethod("GetComponent", new[] { typeof(Type) })
            .Invoke(entity, new object[] { world.Assemblies.CommonType(name) });
        public TrackingItemInfo Item(int id)
        {
            object row = Call(Parser("ItemInfo"), "Get", id);
            return row == null ? null : new TrackingItemInfo { ClassId = id, Icon = (string)Get(row, "Icon"),
                AgioItemId = (int)Get(row, "AgioItemId"), ItemType = Convert.ToInt32(Get(row, "ItemType")), Quality = Convert.ToInt32(Get(row, "Quality")) };
        }
        public string MonsterIcon(int id) => "ItemIcon/GameHeadIcon/Monster/G_" + (int)Get(Call(Parser("MonsterInfo"), "Get", id), "IconId");
        public string EntityIcon(int map, int placement)
        {
            object wrap = Placement(map, placement);
            if (wrap == null) return null;
            object spawn = Get(wrap, "DefSpawnEntityInfo");
            object forest = Parser("WorldStageTypeForestInfo");
            var monster = Enum.ToObject(world.Assemblies.CommonType("MapEntityWorldStageType"), 1);
            if ((bool)Call(forest, "IsParentRelation", monster, Get(spawn, "StageType")))
            {
                object prefab = Call(world.Data.DataCenter, "GetContainerPrefab", map, placement);
                object stage = Component(prefab, "LoStageBehStageComponent");
                var ids = stage == null ? null : (IList)Get(Get(stage, "Info"), "StageIds");
                if (ids == null || ids.Count == 0) { Debug.LogError("地图上的怪物没有LoStageBehStageComponent: " + map + "/" + placement); return null; }
                object stageInfo = Call(Parser("StageInfo"), "Get", (int)ids[0]);
                if (stageInfo == null) { Debug.LogError("配置了不存在的stageId: " + ids[0]); return null; }
                object monsters = Call(Parser("StageMonsterArrayInfo"), "GenerateByStage", stageInfo);
                int main = (int)Call(Singleton("Formula"), "GetMainMonster", Singleton("Parsers"), monsters);
                return MonsterIcon(main);
            }
            return spawn == null ? null : (string)Get(Call(Parser("EntityExtendParameterInfo"), "Get", (int)Get(spawn, "ClassId")), "Icon");
        }
        public string EntityHeadPath(int map, int placement)
        {
            object wrap = Placement(map, placement);
            if (wrap == null) return string.Empty;
            int area = (int)Get(Get(wrap, "PosInfo"), "Area");
            object areaInfo = Call(Parser("MapAreaInfo"), "Get", map, area);
            string tag = (string)Call(Parser("MapLogicEntityTagInfo"), "GetEntityTag", map, placement);
            return headPath((int)Get(Get(wrap, "DefSpawnEntityInfo"), "ClassId"), map, (string)Get(areaInfo, "AreaTag"), tag);
        }
        public string DefaultHeadPath => "WorldStageIconhead/0default_icon_Head";
        public List<Pos2d> EntityBody(int map, int placement)
        {
            object wrap = Placement(map, placement);
            if (wrap == null) return null;
            object prefab = Call(world.Data.DataCenter, "GetCommonPrefab", (int)Get(Get(wrap, "DefSpawnEntityInfo"), "ClassId"));
            object transform = Component(prefab, "GridTransformComponent");
            var offsets = (IEnumerable)Call(Get(transform, "Info"), "GetBodyRange");
            Pos2d origin = Grid(Get(Get(wrap, "PosInfo"), "Pos"));
            return offsets.Cast<object>().Select(offset => origin + Grid(offset)).ToList();
        }
        public static Pos2d Grid(object value) => new Pos2d((int)Get(value, "X"), (int)Get(value, "Y"));
        public static object Get(object value, string name) => value == null ? null : NativeMap14SharedPrefabs.Get(value, name);
        public static object Call(object value, string name, params object[] args)
        {
            if (value == null) throw new ArgumentNullException(name);
            var candidates = value.GetType().GetMethods().Where(m => m.Name == name && !m.IsGenericMethodDefinition && m.GetParameters().Length == args.Length)
                .Where(m => m.GetParameters().Select((p, i) => args[i] == null || p.ParameterType.IsInstanceOfType(args[i])).All(v => v)).ToArray();
            if (candidates.Length != 1) throw new MissingMethodException(value.GetType().FullName, name);
            return candidates[0].Invoke(value, args);
        }
    }
}
