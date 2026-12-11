using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using GConfig;
using UnityEngine;
using Zjcs.Offline.World.NativeMap14SharedEntities;

namespace Zjcs.Offline.World.NativeMapEquipmentPresentation
{
    public static class NativeMapEquipmentConfiguration
    {
        [Serializable] private sealed class Catalog
        { public string Manifest; public Entry[] Entries; }
        [Serializable] private sealed class Entry
        { public string Config, Resource, OriginalPath, Sha256; }

        // The map's existing parser manager owns these registrations and their
        // original PostParse links into the already loaded ItemInfo rows.
        public static void Load(NativeMap14SharedAssemblies shared, ConfigManager manager)
        {
            if (shared == null) throw new ArgumentNullException(nameof(shared));
            if (!manager) throw new ArgumentNullException(nameof(manager));
            if (manager.GetParser(shared.CommonType("ItemInfoParser")) == null)
                throw new InvalidOperationException("Load the owning original item configuration first.");
            var asset = Resources.Load<TextAsset>("MainlineSharedWorld/EquipmentConfiguration/catalog");
            if (!asset) throw new InvalidOperationException("Original map equipment configuration is absent.");
            var catalog = JsonUtility.FromJson<Catalog>(asset.text);
            if (string.IsNullOrEmpty(catalog.Manifest) || catalog.Entries == null ||
                !catalog.Entries.Select(entry => entry.Config).SequenceEqual(new[] { "EquipTypeInfo", "EquipInfo" }))
                throw new InvalidOperationException("Original map equipment configuration closure differs.");
            var paths = new Dictionary<string, string>(StringComparer.Ordinal);
            foreach (var entry in catalog.Entries)
            {
                var data = Resources.Load<TextAsset>(entry.Resource);
                if (!data) throw new InvalidOperationException("Original equipment table is absent: " + entry.Config);
                NativeMap14SharedAssemblies.Verify(data.bytes, entry.Sha256);
                paths.Add(entry.OriginalPath, entry.Resource + ".bytes");
            }
            var types = catalog.Entries.Select(entry => shared.CommonType(entry.Config + "Parser")).ToArray();
            if (types.Any(type => manager.GetParser(type) != null))
                throw new InvalidOperationException("Original map equipment configuration is already registered.");
            var previousFactory = FileLoader.sFileLoader;
            var previousLoader = manager.FileLoader;
            var previousTransform = manager.PathTransformFunc;
            try
            {
                FileLoader.SetupFileLoader(new DefaultFileLoader());
                manager.Initialize("", false, 0);
                manager.PathTransformFunc = path => paths.TryGetValue(path, out var local) ? local
                    : throw new InvalidOperationException("Original equipment path is unbound: " + path);
                manager.RegisterTypes(types);
                for (int i = 0; i < types.Length; i++)
                {
                    var parser = manager.GetParser(types[i]);
                    var attribute = shared.CommonType(catalog.Entries[i].Config).GetCustomAttribute<ConfigAttribute>();
                    var request = parser.Parse(attribute.LoadPhases, false)
                        ?? throw new InvalidOperationException("Original equipment table phase was rejected.");
                    manager.Wait(new[] { request });
                    if (!request.Success) throw new InvalidOperationException("Original equipment table failed: " + types[i]);
                }
                foreach (var type in types) manager.GetParser(type).PostParse();
            }
            finally
            {
                FileLoader.SetupFileLoader(previousLoader);
                try { manager.Initialize("", false, 0); manager.PathTransformFunc = previousTransform; }
                finally { FileLoader.SetupFileLoader(previousFactory); }
            }
        }
    }
}
