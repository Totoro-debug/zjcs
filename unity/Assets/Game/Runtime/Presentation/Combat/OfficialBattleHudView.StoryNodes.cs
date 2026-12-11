using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Presentation.Combat
{
    public sealed partial class OfficialBattleHudView
    {
        private IProfessionStoryNodeRegister storyNodes;
        [Serializable] private sealed class StoryNodeCatalog
        {
            public string manifest;
            public StoryNodeBinding[] registrations;
        }
        [Serializable] private sealed class StoryNodeBinding
        {
            public string owner;
            public bool enabled;
            public string[] keys, paths;
        }

        public void BindStoryNodes(IProfessionStoryNodeRegister nodes) => storyNodes = nodes;

        private void MountStoryNodes()
        {
            if (storyNodes == null) return;
            var source = Resources.Load<TextAsset>("Combat/current-hud-story-nodes");
            if (source == null) throw new InvalidOperationException("Restore the current battle HUD story registrations.");
            var catalog = JsonUtility.FromJson<StoryNodeCatalog>(source.text);
            if (string.IsNullOrEmpty(catalog.manifest) || catalog.registrations == null)
                throw new InvalidOperationException("The battle HUD story registration source differs.");
            foreach (var binding in catalog.registrations)
            {
                var owner = renderer.Find(binding.owner);
                if (owner == null || binding.keys == null || binding.paths == null || binding.keys.Length != binding.paths.Length)
                    throw new InvalidOperationException("Original battle HUD story registration owner is unbound.");
                var register = owner.AddComponent<StoryNodeRegister>();
                register.enabled = binding.enabled;
                register.StoryNodeKeys = new List<string>(binding.keys);
                register.StoryNodes = new List<GameObject>();
                foreach (string path in binding.paths)
                {
                    var target = renderer.Find(path);
                    if (target == null) throw new InvalidOperationException("Original battle HUD story target is unbound: " + path);
                    register.StoryNodes.Add(target);
                }
                register.Init(storyNodes);
            }
        }
    }
}
