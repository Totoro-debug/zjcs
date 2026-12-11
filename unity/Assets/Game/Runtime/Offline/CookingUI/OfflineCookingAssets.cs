using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.ItemMergeUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.CookingUI;

namespace Zjcs.Offline.CookingUI
{
    [Serializable] public sealed class CookingViewData
    {
        public string Manifest;
        public ItemMergeViewItem[] Items;
        public int PlayerExpItemId;
        public ItemMergeViewText[] Texts;
        public CookingIconEffect[] Effects;
    }

    // Original window resources; the scene supplies its live player and services.
    public sealed class OfflineCookingAssets : ScriptableObject
    {
        public GameObject Panel, Row, DefaultIconPrefab;
        public ItemMergeViewPrefab[] ItemTypes, ItemOverrides;
        public ItemIconConfig IconConfig;
        public ItemIconAttachmentConfig AttachmentConfig;
        public Color LightRed;
        public OfflineProfessionImageCatalog Images;
        public TextAsset Configuration;
        private CookingViewData data;
        private Dictionary<int, ItemMergeViewItem> items;
        private Dictionary<string, string> texts;
        private Dictionary<int, CookingIconEffect> effects;

        public static OfflineCookingAssets LoadDefault() => Resources.Load<OfflineCookingAssets>("Cooking/Native/OfflineCookingAssets")
            ?? throw new InvalidOperationException("Original cooking UI assets are unavailable.");
        public CookingViewData Data { get { EnsureLoaded(); return data; } }
        public IReadOnlyDictionary<string, string> Texts { get { EnsureLoaded(); return texts; } }
        public ItemMergeViewItem Item(int id)
        {
            EnsureLoaded();
            return items.TryGetValue(id, out var value) ? value
                : throw new InvalidOperationException("Original cooking item definition is unbound: " + id);
        }
        public CookingIconEffect Effect(int id)
        {
            EnsureLoaded();
            return effects.TryGetValue(id, out var value) ? value
                : throw new InvalidOperationException("Original cooking icon effect is unbound: " + id);
        }
        public GameObject IdPrefab(int id)
        {
            EnsureLoaded();
            var row = ItemOverrides.FirstOrDefault(value => value.Id == id);
            return row == null ? null : row.Prefab ? row.Prefab
                : throw new InvalidOperationException("Original cooking icon ID override is unbound: " + id);
        }
        public GameObject TypePrefab(int type)
        {
            EnsureLoaded();
            var row = ItemTypes.FirstOrDefault(value => value.Id == type);
            var prefab = row == null ? DefaultIconPrefab : row.Prefab;
            return prefab ? prefab : throw new InvalidOperationException("Original cooking icon type is unbound: " + type);
        }
        private void EnsureLoaded()
        {
            if (data != null) return;
            if (!Panel || !Row || !DefaultIconPrefab || !IconConfig || !AttachmentConfig || !Images || !Configuration
                || ItemTypes == null || ItemOverrides == null) throw new InvalidOperationException("Original cooking resource bindings are incomplete.");
            var parsed = JsonUtility.FromJson<CookingViewData>(Configuration.text);
            if (parsed == null || string.IsNullOrEmpty(parsed.Manifest) || parsed.Items == null || parsed.Texts == null || parsed.Effects == null)
                throw new InvalidOperationException("Original cooking item/view inputs are incomplete.");
            items = parsed.Items.ToDictionary(value => value.ClassId);
            texts = parsed.Texts.ToDictionary(value => value.Key, value => value.Value);
            effects = parsed.Effects.ToDictionary(value => value.Id);
            data = parsed;
        }
    }
}
