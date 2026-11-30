using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Presentation.Inventory
{
    public sealed partial class OfficialInventoryPanelView
    {
        [Serializable] private sealed class StoryRegistrations
        { public string Manifest; public StoryRegistration[] Registrations; }
        [Serializable] private sealed class StoryRegistration
        { public string Owner; public bool Enabled; public string[] Keys, Nodes; }

        // Resolve the original serialized registration lists against the retained
        // original hierarchy. The shared component owns enable/disable registration.
        public void BindStoryNodes(IProfessionStoryNodeRegister manager)
        {
            if (manager == null) throw new ArgumentNullException(nameof(manager));
            var resource = Resources.Load<TextAsset>("Inventory/story-nodes");
            if (!resource) throw new InvalidOperationException("Original inventory story registrations are unavailable.");
            var source = JsonUtility.FromJson<StoryRegistrations>(resource.text);
            if (source?.Manifest != "911_156995" || source.Registrations == null)
                throw new InvalidOperationException("Original inventory story registration source differs.");
            GameObject Resolve(string path)
            {
                if (path == null) return null;
                if (!nodes.TryGetValue(path, out RectTransform target) || !target)
                    throw new InvalidOperationException("Original inventory story hierarchy differs: " + path);
                return target.gameObject;
            }
            foreach (var row in source.Registrations)
            {
                var owner = Resolve(row.Owner);
                var registration = owner.GetComponent<StoryNodeRegister>() ?? owner.AddComponent<StoryNodeRegister>();
                registration.StoryNodeKeys = new List<string>(row.Keys);
                registration.StoryNodes = new List<GameObject>();
                foreach (string target in row.Nodes) registration.StoryNodes.Add(Resolve(target));
                registration.enabled = row.Enabled;
                registration.Init(manager);
            }
        }
    }
}
