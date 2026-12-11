using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using GConfig;
using UnityEngine;
using Zjcs.Offline.Progression;
using Zjcs.Offline.World.NativeMap14SharedEntities;

namespace Zjcs.Offline.World.MainlinePlayerState
{
    // Save-address adaptation only. The original table resolves placement tags;
    // the original player/condition implement blackboard storage and queries.
    public sealed class MainlineMapLogicCompletion
    {
        [Serializable] private sealed class Catalog { public string Manifest, Resource, OriginalPath, Sha256; }
        readonly NativeMap14SharedAssemblies shared;
        readonly object player, parser, hub;
        readonly Type conditionType;
        readonly MethodInfo isMet, update, getTag, getInfo;
        readonly HashSet<string> published = new HashSet<string>(StringComparer.Ordinal);
        readonly Dictionary<string, object> conditions = new Dictionary<string, object>(StringComparer.Ordinal);

        public MainlineMapLogicCompletion(MainlineSharedWorld world, object player)
        {
            if (world?.IsLoaded != true || player == null) throw new InvalidOperationException("Original loaded map and player are required.");
            shared = world.Assemblies; this.player = player;
            parser = Load(shared, world.Configuration.Manager);
            getTag = parser.GetType().GetMethod("GetEntityTag", new[] { typeof(int), typeof(int) });
            getInfo = parser.GetType().GetMethod("Get", new[] { typeof(string) });
            var hubType = shared.CommonType("ICondition").GetNestedType("DataHub");
            hub = Activator.CreateInstance(hubType, new[] { player });
            conditionType = shared.CommonType("MapLogicEntityEndByTagCondition");
            isMet = conditionType.GetMethod("IsMet", new[] { hubType });
            update = player.GetType().GetMethod("UpdateBlackboardData").MakeGenericMethod(typeof(long));
        }

        public bool IsMet(string tag)
        {
            if (string.IsNullOrWhiteSpace(tag)) throw new InvalidDataException("Original logic entity tag is required.");
            if (!conditions.TryGetValue(tag, out var condition))
            {
                condition = Activator.CreateInstance(conditionType);
                conditionType.GetField("Tag").SetValue(condition, tag);
                conditions.Add(tag, condition);
            }
            return (bool)isMet.Invoke(condition, new[] { hub });
        }

        public void Synchronize(OfflineMainlineSave save)
        {
            if (save?.World == null) throw new ArgumentNullException(nameof(save));
            foreach (string record in save.World.CompletedEntityTags)
            {
                if (published.Contains(record)) continue;
                string tag = RecordedTag(record);
                if (tag != null && !IsMet(tag))
                {
                    var key = Activator.CreateInstance(shared.CommonType("BlackboardDataKeyMapLogicEntityEnd"), tag);
                    update.Invoke(player, new[] { key, (object)1L });
                }
                published.Add(record);
            }
        }

        string RecordedTag(string record)
        {
            if (string.IsNullOrWhiteSpace(record)) throw new InvalidDataException("Saved map completion record is empty.");
            var parts = record.Split(':');
            if (parts.Length != 3 || parts[1] != "entity" || !parts[0].StartsWith("map", StringComparison.Ordinal)
                || !int.TryParse(parts[0].Substring(3), out int map) || !int.TryParse(parts[2], out int placement))
                return record; // Existing explicit official tag records retain their identity.
            var tag = (string)getTag.Invoke(parser, new object[] { map, placement });
            if (string.IsNullOrEmpty(tag)) return null;
            var info = getInfo.Invoke(parser, new object[] { tag });
            return (bool)NativeMap14SharedPrefabs.Get(info, "IsRecordBlackbroad") ? tag : null;
        }

        static object Load(NativeMap14SharedAssemblies shared, ConfigManager manager)
        {
            var asset = Resources.Load<TextAsset>("MainlineSharedWorld/MapLogicCompletion/catalog");
            if (!asset) throw new InvalidOperationException("Original logic-tag configuration is absent.");
            var catalog = JsonUtility.FromJson<Catalog>(asset.text);
            if (string.IsNullOrEmpty(catalog.Manifest)) throw new InvalidOperationException("Original logic-tag source differs.");
            var payload = Resources.Load<TextAsset>(catalog.Resource);
            if (!payload) throw new InvalidOperationException("Original logic-tag table is absent.");
            NativeMap14SharedAssemblies.Verify(payload.bytes, catalog.Sha256);
            var type = shared.CommonType("MapLogicEntityTagInfoParser");
            if (manager.GetParser(type) != null) return manager.GetParser(type);
            var factory = FileLoader.sFileLoader; var loader = manager.FileLoader; var transform = manager.PathTransformFunc;
            try
            {
                FileLoader.SetupFileLoader(new DefaultFileLoader()); manager.Initialize("", false, 0);
                manager.PathTransformFunc = path => path == catalog.OriginalPath ? catalog.Resource + ".bytes"
                    : throw new InvalidOperationException("Unbound original logic-tag configuration path: " + path);
                manager.RegisterTypes(new[] { type });
                var parser = manager.GetParser(type);
                var attribute = shared.CommonType("MapLogicEntityTagInfo").GetCustomAttribute<ConfigAttribute>();
                var request = parser.Parse(attribute.LoadPhases, false);
                if (request == null) throw new InvalidOperationException("Original logic-tag phase was rejected.");
                manager.Wait(new[] { request });
                if (!request.Success) throw new InvalidOperationException("Original logic-tag parsing failed.");
                parser.PostParse(); return parser;
            }
            finally
            {
                FileLoader.SetupFileLoader(loader);
                try { manager.Initialize("", false, 0); manager.PathTransformFunc = transform; }
                finally { FileLoader.SetupFileLoader(factory); }
            }
        }
    }
}
