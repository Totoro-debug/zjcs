using System;
using System.Collections.Generic;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using UnityEngine;

namespace Zjcs.Official.DungeonImages
{
    public static class OfficialDungeonSpriteCatalog
    {
        const string CatalogSha256 = "0edb530150d2085d45ce387dc1e25c33ba6e295e4f3acf41df44c869904603b3";
        [Serializable] sealed class Document { public string manifest; public Entry[] entries; }
        [Serializable] sealed class Entry { public string key, resource, sha256, identity, name; }
        static Dictionary<string, Entry> entries;
        static readonly Dictionary<string, Sprite> loaded = new Dictionary<string, Sprite>(StringComparer.Ordinal);

        public static Sprite LoadOriginal(string bundle, string spriteName)
        {
            EnsureCatalog();
            string key = "Sprites/" + Path.GetFileNameWithoutExtension(bundle) + "/" + spriteName + ".png";
            if (!entries.TryGetValue(key, out var entry)) throw new InvalidDataException("Unbound original dungeon image: " + key);
            return Load(key, entry.sha256);
        }

        public static Sprite Load(string key, string expectedHash)
        {
            if (string.IsNullOrEmpty(key)) return null;
            EnsureCatalog();
            if (!entries.TryGetValue(key, out var entry) || entry.sha256 != expectedHash)
                throw new InvalidDataException("Current dungeon Sprite binding differs: " + key);
            if (loaded.TryGetValue(key, out var sprite) && sprite != null) return sprite;
            var reference = Resources.Load<OfficialDungeonSpriteReference>(entry.resource);
            if (reference == null || reference.Sprite == null || reference.SourceSha256 != entry.sha256
                || reference.SourceIdentity != entry.identity || reference.Sprite.name != entry.name)
                throw new InvalidDataException("Current native dungeon Sprite resource is missing or differs: " + key);
            loaded[key] = reference.Sprite;
            return reference.Sprite;
        }

        static void EnsureCatalog()
        {
            if (entries != null) return;
            var text = Resources.Load<TextAsset>("Dungeons/Images/catalog");
            if (text == null) throw new InvalidDataException("Current dungeon Sprite catalog is missing.");
            using (var hash = SHA256.Create())
            {
                var actual = new StringBuilder(64);
                foreach (byte value in hash.ComputeHash(Encoding.UTF8.GetBytes(text.text))) actual.Append(value.ToString("x2"));
                if (actual.ToString() != CatalogSha256) throw new InvalidDataException("Current dungeon Sprite catalog hash differs.");
            }
            var document = JsonUtility.FromJson<Document>(text.text);
            if (document == null || string.IsNullOrEmpty(document.manifest) || document.entries == null || document.entries.Length != 442)
                throw new InvalidDataException("Current dungeon Sprite catalog is incomplete.");
            var index = new Dictionary<string, Entry>(StringComparer.Ordinal);
            foreach (var entry in document.entries)
            {
                if (entry == null || string.IsNullOrEmpty(entry.key) || !entry.key.StartsWith("Sprites/", StringComparison.Ordinal)
                    || string.IsNullOrEmpty(entry.resource) || !entry.resource.StartsWith("Dungeons/Images/References/", StringComparison.Ordinal)
                    || entry.key.Contains("..") || entry.resource.Contains("..") || index.ContainsKey(entry.key))
                    throw new InvalidDataException("Current dungeon Sprite loading key is invalid.");
                index.Add(entry.key, entry);
            }
            entries = index;
        }
    }
}
