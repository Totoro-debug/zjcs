using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using UnityEngine;

namespace Zjcs.Offline.World
{
    public sealed class MainlineEntitySpriteLibrary : IDisposable
    {
        private sealed class SharedPackage
        {
            public AssetBundle Bundle;
            public string AliasPrefix;
            public int References;
        }

        // The pinned Map13 and Map14 conversions share original serialized
        // files. Their per-map asset aliases in the Windows bundles differ.
        private static readonly Dictionary<(string Source, string Key), SharedPackage> SharedPackages =
            new Dictionary<(string, string), SharedPackage>();

        private readonly string source;
        private readonly string aliasPrefix;
        private readonly Dictionary<string, (string Key, string Sha256, TextAsset Data)> packages;
        private readonly Dictionary<string, (string Key, string Package, string Alias, string Name)> sprites;
        private readonly Dictionary<string, string> renderers;
        private readonly Dictionary<string, SharedPackage> loaded = new Dictionary<string, SharedPackage>();
        private readonly Dictionary<string, Sprite> cached = new Dictionary<string, Sprite>();
        private bool disposed;

        public MainlineEntitySpriteLibrary(string source, int mapId,
            IEnumerable<(string Key, string Sha256, TextAsset Data)> packages,
            IEnumerable<(string Key, string Package, string Alias, string Name)> sprites,
            IEnumerable<(string Source, string Sprite)> renderers)
        {
            if (string.IsNullOrEmpty(source)) throw new InvalidDataException("Original mainline sprite version differs.");
            this.source = source;
            aliasPrefix = "__zjcs/map" + mapId + "/native/";
            this.packages = packages.ToDictionary(package => package.Key);
            this.sprites = sprites.ToDictionary(sprite => sprite.Key);
            this.renderers = renderers.ToDictionary(renderer => renderer.Source, renderer => renderer.Sprite);
        }

        public Sprite ForRenderer(string sourceKey)
        {
            RequireOpen();
            if (!renderers.TryGetValue(sourceKey, out string spriteKey))
                throw new InvalidDataException("Original SpriteRenderer identity is absent: " + sourceKey);
            return string.IsNullOrEmpty(spriteKey) ? null : Require(spriteKey);
        }

        public Sprite Require(string key)
        {
            RequireOpen();
            if (cached.TryGetValue(key, out Sprite value)) return value;
            if (!sprites.TryGetValue(key, out var entry))
                throw new InvalidDataException("Original sprite identity is absent: " + key);
            value = LoadAsset<Sprite>(entry.Package, entry.Alias);
            if (!value || value.name != entry.Name)
                throw new InvalidDataException("Original packed sprite failed to load: " + key);
            cached.Add(key, value);
            return value;
        }

        public T LoadAsset<T>(string key, string alias) where T : UnityEngine.Object
        {
            SharedPackage package = Acquire(key);
            if (package.AliasPrefix != aliasPrefix && alias.StartsWith(aliasPrefix, StringComparison.Ordinal))
                alias = package.AliasPrefix + alias.Substring(aliasPrefix.Length);
            return package.Bundle.LoadAsset<T>(alias);
        }

        public AssetBundle Package(string key) => Acquire(key).Bundle;

        private SharedPackage Acquire(string key)
        {
            RequireOpen();
            if (loaded.TryGetValue(key, out var package)) return package;
            if (!packages.TryGetValue(key, out var entry) || !entry.Data)
                throw new InvalidDataException("Original sprite package is not retained: " + key);
            byte[] bytes = entry.Data.bytes;
            using (var hash = SHA256.Create())
                if (BitConverter.ToString(hash.ComputeHash(bytes)).Replace("-", "").ToLowerInvariant() != entry.Sha256)
                    throw new InvalidDataException("Native sprite package bytes differ: " + key);

            var identity = (source, key);
            if (!SharedPackages.TryGetValue(identity, out package))
            {
                AssetBundle bundle = AssetBundle.LoadFromMemory(bytes);
                if (!bundle) throw new InvalidDataException("Native Windows sprite package failed to load: " + key);
                package = new SharedPackage { Bundle = bundle, AliasPrefix = aliasPrefix };
                SharedPackages.Add(identity, package);
            }
            package.References++;
            loaded.Add(key, package);
            return package;
        }

        private void RequireOpen()
        {
            if (disposed) throw new ObjectDisposedException(GetType().Name);
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            cached.Clear();
            foreach (var entry in loaded)
            {
                SharedPackage package = entry.Value;
                if (--package.References != 0) continue;
                SharedPackages.Remove((source, entry.Key));
                if (package.Bundle) package.Bundle.Unload(true);
            }
            loaded.Clear();
        }
    }
}
