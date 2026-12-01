using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.PartnersUI;

namespace Zjcs.Offline.PartnersUI
{
    // Current NpcModelOverrideInitAnimConfig and original NpcUtils branches.
    public sealed class OfflinePartnerNpcInitialAnimations
    {
        [Serializable] sealed class Definition { public string manifest; public Entry[] overrides; }
        [Serializable] sealed class Entry { public int npcId; public string animation; }
        readonly Dictionary<int, string> overrides = new Dictionary<int, string>();
        static OfflinePartnerNpcInitialAnimations current;
        public string Manifest { get; }

        public OfflinePartnerNpcInitialAnimations(string json)
        {
            var data = JsonUtility.FromJson<Definition>(json);
            if (data == null || string.IsNullOrEmpty(data.manifest) || data.overrides == null)
                throw new InvalidOperationException("Original NPC initial-animation configuration is incomplete.");
            Manifest = data.manifest;
            foreach (var row in data.overrides) overrides.Add(row.npcId, row.animation);
        }

        public static OfflinePartnerNpcInitialAnimations LoadDefault()
        {
            if (current != null) return current;
            var asset = Resources.Load<TextAsset>("Partners/npc-initial-animations");
            if (!asset) throw new InvalidOperationException("Original NPC initial-animation configuration is unbound.");
            return current = new OfflinePartnerNpcInitialAnimations(asset.text);
        }

        public bool TryGetOverride(int npcId, out string animation)
        {
            if (overrides.TryGetValue(npcId, out animation) && !string.IsNullOrEmpty(animation)) return true;
            animation = string.Empty;
            return false;
        }

        public string GetStartingAnimName(int npcId)
            => TryGetOverride(npcId, out string value) ? value : $"npc_{npcId}/idle_01";

        public bool TryOverride(GameObject model, int npcId, bool loop = true)
        {
            if (!model || !TryGetOverride(npcId, out string name)) return false;
            var proxy = model.GetComponent<SkeletonGraphicProxy>();
            if (!proxy || !proxy.SkeletonGraphic) return false;
            var actor = proxy.SkeletonGraphic.GetComponent<PartnerNativeUiActor>();
            if (!actor) throw new InvalidOperationException("Bind the original NPC graphic to its native actor.");
            actor.PlayAnimation(name, loop);
            return true;
        }
    }
}
