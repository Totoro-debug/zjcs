using System;
using UnityEngine;
using Zjcs.Official.BattleMaterialPlayables;
using Zjcs.Offline.ProfessionUI;

namespace Zjcs.Presentation.Combat
{
    // The native skeleton owns its material instances. This restores the original
    // root interface and serialized references consumed by material playables.
    internal static class OfficialBattleActorMaterialBinding
    {
        [Serializable] private sealed class Catalog { public Actor[] actors; }
        [Serializable] private sealed class Actor
        {
            public int entityId;
            public bool enabled;
            public string renderer, appearance, appearanceLite;
        }
        private static Catalog catalog;

        public static MeshMaterialProperty Bind(Transform root, int entityId)
        {
            if (root.GetComponent<MeshMaterialProperty>()) return null;
            if (catalog == null)
            {
                var asset = Resources.Load<TextAsset>("Combat/actor-material-bindings");
                if (!asset) throw new InvalidOperationException("Original actor material bindings are missing.");
                catalog = JsonUtility.FromJson<Catalog>(asset.text);
                if (catalog == null || catalog.actors == null)
                    throw new InvalidOperationException("Original actor material bindings are invalid.");
            }
            var actor = Array.Find(catalog.actors, value => value.entityId == entityId);
            var scoped = BattleNativeMonsterAssets.Locate(entityId)?.PresentationResource("actor-material-bindings");
            var scopedAsset = string.IsNullOrEmpty(scoped) ? null : Resources.Load<TextAsset>(scoped);
            if (scopedAsset)
            {
                var scopedCatalog = JsonUtility.FromJson<Catalog>(scopedAsset.text);
                actor = Array.Find(scopedCatalog.actors, value => value.entityId == entityId)
                    ?? throw new InvalidOperationException("Original scoped actor material binding is missing: " + entityId);
            }
            if (actor == null) return null;
            var rendererNode = string.IsNullOrEmpty(actor.renderer) ? null : root.Find(actor.renderer);
            // A controlled/non-native actor may not contain this original model.
            if (!rendererNode && !string.IsNullOrEmpty(actor.renderer)) return null;
            var renderer = rendererNode ? rendererNode.GetComponent<MeshRenderer>() : null;
            if (rendererNode && !renderer)
                throw new InvalidOperationException("Original actor MeshRenderer binding is missing: " + entityId);
            string appearancePath = string.IsNullOrEmpty(actor.appearance) ? actor.appearanceLite : actor.appearance;
            var appearance = string.IsNullOrEmpty(appearancePath) ? null : root.Find(appearancePath);
            if (!rendererNode && !appearance) return null;
            if (!string.IsNullOrEmpty(appearancePath) && !appearance)
                throw new InvalidOperationException("Original actor appearance binding is missing: " + entityId);
            var property = root.gameObject.AddComponent<MeshMaterialProperty>();
            property.MeshRenderer = renderer;
            if (appearance) property.SetAppearanceTarget(appearance.gameObject);
            property.enabled = actor.enabled;
            return property;
        }
    }
}
