using System;
using System.Collections.Generic;
using System.IO;
using UnityEngine;
using Zjcs.Official.StoryPlayableRequests;

namespace Zjcs.Offline.World.MainlineStoryPlayables
{
    // Local resource lookup for the original StoryPlayableRegisterConfig keys.
    public sealed class RegisteredStoryPlayableAssets
    {
        [Serializable] private sealed class Entry
        {
            public string key, officialGuid, resource;
        }
        [Serializable] private sealed class Configuration
        {
            public string manifest;
            public Entry[] entries;
        }

        private readonly Dictionary<string, IStoryPrefabAssetProxy> entries =
            new Dictionary<string, IStoryPrefabAssetProxy>(StringComparer.Ordinal);

        public static RegisteredStoryPlayableAssets Load(string resource, string expectedManifest)
        {
            var asset = Resources.Load<TextAsset>(resource);
            if (!asset) throw new InvalidDataException("Original story playable registry is absent: " + resource);
            var config = JsonUtility.FromJson<Configuration>(asset.text);
            if (config == null || string.IsNullOrEmpty(config.manifest) || config.entries == null || config.entries.Length == 0)
                throw new InvalidDataException("Original story playable registry source differs: " + resource);
            var result = new RegisteredStoryPlayableAssets();
            foreach (var entry in config.entries)
            {
                if (entry == null || string.IsNullOrWhiteSpace(entry.key) || string.IsNullOrWhiteSpace(entry.resource)
                    || entry.officialGuid?.Length != 32 || !result.entries.TryAdd(entry.key, new PrefabProxy(entry.resource)))
                    throw new InvalidDataException("Original story playable registry entry is invalid.");
            }
            return result;
        }

        // The original MonoDictionary.TryGetValue lookup returns null for absent keys.
        public IStoryPrefabAssetProxy GetRegisterProxy(string key) => entries.TryGetValue(key, out var value) ? value : null;

        private sealed class PrefabProxy : IStoryPrefabAssetProxy
        {
            private readonly string resource;
            private GameObject prefab;
            public PrefabProxy(string resource) { this.resource = resource; }
            public GameObject Load()
            {
                if (!prefab) prefab = Resources.Load<GameObject>(resource);
                if (!prefab || !prefab.GetComponent<Zjcs.Official.StoryPlayables.MyPlayable>())
                    throw new InvalidDataException("Original registered playable is absent: " + resource);
                return prefab;
            }
            // Resources retains the shared prefab; the original request releases its lookup lease.
            public void Unload() { prefab = null; }
        }
    }
}
