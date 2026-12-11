using System;
using System.Reflection;
using GConfig;
using UnityEngine;
using Zjcs.Offline.World.NativeMap14SharedEntities;

namespace Zjcs.Offline.World.EntityStoryOperations
{
    internal static class NativeEntityStoryConfiguration
    {
        [Serializable] private sealed class Catalog
        { public string Manifest, Resource, OriginalPath, Sha256; }

        internal static void Load(NativeMap14SharedAssemblies shared, ConfigManager manager)
        {
            var asset = Resources.Load<TextAsset>("EntityStoryOperations/catalog");
            if (!asset) throw new InvalidOperationException("Original entity behavior catalog is absent.");
            var catalog = JsonUtility.FromJson<Catalog>(asset.text);
            if (string.IsNullOrEmpty(catalog.Manifest)) throw new InvalidOperationException("Original entity behavior source differs.");
            var payload = Resources.Load<TextAsset>(catalog.Resource);
            if (!payload) throw new InvalidOperationException("Original entity behavior table is absent.");
            NativeMap14SharedAssemblies.Verify(payload.bytes, catalog.Sha256);
            var type = shared.CommonType("MapEntityBehMatchInfoParser");
            if (manager.GetParser(type) != null) return;
            var previousFactory = FileLoader.sFileLoader;
            var previousLoader = manager.FileLoader;
            var previousTransform = manager.PathTransformFunc;
            try
            {
                FileLoader.SetupFileLoader(new DefaultFileLoader());
                manager.Initialize("", false, 0);
                manager.PathTransformFunc = path => path == catalog.OriginalPath ? catalog.Resource + ".bytes"
                    : throw new InvalidOperationException("Original entity behavior path is unbound: " + path);
                manager.RegisterTypes(new[] { type });
                var parser = manager.GetParser(type) ?? throw new InvalidOperationException("Original entity behavior parser registration failed.");
                var attribute = shared.CommonType("MapEntityBehMatchInfo").GetCustomAttribute<ConfigAttribute>();
                var request = parser.Parse(attribute.LoadPhases, false)
                    ?? throw new InvalidOperationException("Original entity behavior phase was rejected.");
                manager.Wait(new[] { request });
                if (!request.Success) throw new InvalidOperationException("Original entity behavior parsing failed.");
                parser.PostParse();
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
