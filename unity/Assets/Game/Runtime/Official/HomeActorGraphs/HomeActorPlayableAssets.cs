using System;
using System.Collections.Generic;
using Newtonsoft.Json.Linq;
using UnityEngine;

namespace Zjcs.Official.HomeActorGraphs
{
    public sealed class HomeActorPlayableAssets : ScriptableObject
    {
        [Serializable]
        public sealed class Binding
        {
            public string Identity;
            public string Name;
            public GameObject Prefab;
        }

        public Binding[] Prefabs;
        private Dictionary<string, Binding> bindings;

        public static HomeActorPlayableAssets Load()
            => Resources.Load<HomeActorPlayableAssets>("Home/ActorGraphs/playables")
                ?? throw new InvalidOperationException("Original Home graph playable assets are unavailable.");

        public GameObject Resolve(string identity, JObject descriptor)
        {
            if (bindings == null)
            {
                var candidate = new Dictionary<string, Binding>(StringComparer.Ordinal);
                foreach (var entry in Prefabs ?? throw new InvalidOperationException("Original Home playable bindings are missing."))
                {
                    if (entry == null || string.IsNullOrEmpty(entry.Identity) || string.IsNullOrEmpty(entry.Name)
                        || !entry.Prefab || entry.Prefab.name != entry.Name || candidate.ContainsKey(entry.Identity))
                        throw new InvalidOperationException("Original Home playable binding is invalid.");
                    candidate.Add(entry.Identity, entry);
                }
                bindings = candidate;
            }
            if ((string)descriptor?["kind"] != "GameObject" || !bindings.TryGetValue(identity, out var binding)
                || (string)descriptor["name"] != binding.Name)
                throw new InvalidOperationException("Original Home graph playable identity differs: " + identity);
            return binding.Prefab;
        }
    }
}
