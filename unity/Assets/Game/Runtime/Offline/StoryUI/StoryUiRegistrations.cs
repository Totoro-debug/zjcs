using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.Story
{
    // Restore serialized registrations omitted by the older retained UI hosts.
    // Original components own registration across enable/disable and destruction.
    public static class StoryUiRegistrations
    {
        [Serializable] private sealed class Document
        { public string Manifest; public Prefab[] Prefabs; public Registration[] Registrations; }
        [Serializable] private sealed class Prefab
        { public string Name; public Registration[] Registrations; }
        [Serializable] private sealed class Registration
        { public string Owner; public bool Enabled; public string[] Keys, Nodes; }

        public static void Bind(TextAsset resource, string prefab, Func<string, GameObject> resolve,
            IProfessionStoryNodeRegister manager)
        {
            if (!resource || resolve == null || manager == null) throw new ArgumentNullException();
            var source = JsonUtility.FromJson<Document>(resource.text);
            if (source == null || string.IsNullOrEmpty(source.Manifest))
                throw new InvalidOperationException("Original story registration source differs: " + resource.name);
            var rows = source.Prefabs == null ? source.Registrations
                : source.Prefabs.Single(value => value.Name == prefab).Registrations;
            if (rows == null) throw new InvalidOperationException("Original story registrations are unavailable: " + prefab);
            GameObject Resolve(string path)
            {
                if (path == null) return null;
                var target = resolve(path);
                if (!target) throw new InvalidOperationException("Original story registration hierarchy differs: " + path);
                return target;
            }
            // Resolve the complete original lists before changing the live registrations.
            var bindings = rows.Select(row => (Row: row, Owner: Resolve(row.Owner),
                Targets: row.Nodes.Select(Resolve).ToList())).ToArray();
            foreach (var binding in bindings)
            {
                var legacy = binding.Owner.GetComponent<Zjcs.Official.StoryNodes.StoryNodeRegister>();
                if (legacy)
                {
                    legacy.enabled = false;
                    legacy.StoryNodeKeys = new List<string>(binding.Row.Keys);
                    legacy.StoryNodes = binding.Targets;
                    legacy.NodeRegisterManager = manager as Zjcs.Official.StoryNodes.IStoryNodeRegisterMgr
                        ?? throw new InvalidOperationException("The shared story registration bridge is unavailable.");
                    legacy.enabled = binding.Row.Enabled;
                    continue;
                }
                var component = binding.Owner.GetComponent<StoryNodeRegister>() ?? binding.Owner.AddComponent<StoryNodeRegister>();
                component.enabled = false;
                component.StoryNodeKeys = new List<string>(binding.Row.Keys);
                component.StoryNodes = binding.Targets;
                component.Init(manager);
                component.enabled = binding.Row.Enabled;
            }
        }
    }
}
