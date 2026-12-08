using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.ItemMergeUI
{
    [Serializable]
    public sealed class ItemMergeViewItem : IProfessionItemInfo
    {
        public int ClassId, ItemType, Quality, Rank;
        public string NameKey, RawIcon, IconEffect;
        public bool CanOverlap;
        int IProfessionItemInfo.ClassId => ClassId;
        Quality IProfessionItemInfo.Quality => (Quality)Quality;
        public string Icon => RawIcon;
        string IProfessionItemInfo.IconEffect => IconEffect;
        bool IProfessionItemInfo.CanOverlap => CanOverlap;
        public object GetFakeIcon() => new Zjcs.Official.ItemMergeUI.RightSubstringArg(NameKey, 4);
    }

    [Serializable] public sealed class ItemMergeViewText { public string Key, Value; }
    [Serializable] public sealed class ItemMergeViewPrefab { public int Id; public GameObject Prefab; }
    [Serializable] public sealed class ItemMergeViewData
    {
        public string Manifest;
        public ItemMergeViewItem[] Items;
        public int[] ShowCanMergeRedDotItemTypes;
        public int PlayerExpItemId;
        public int MoneyId, FunctionType;
        public ItemMergeViewText[] Texts;
    }

    // Native UI resources and the exact selected item/parser inputs. Inventory
    // and window lifetime belong to the enclosing scene, never this asset.
    public sealed class OfflineItemMergeAssets : ScriptableObject
    {
        public GameObject Panel, TargetDialog, DefaultIconPrefab;
        public ItemMergeViewPrefab[] ItemTypes, ItemOverrides;
        public ItemIconConfig IconConfig;
        public ItemIconAttachmentConfig AttachmentConfig;
        public Color LightRed;
        public OfflineProfessionImageCatalog Images;
        public TextAsset Configuration;
        private ItemMergeViewData data;
        private Dictionary<int, ItemMergeViewItem> items;
        private Dictionary<string, string> texts;

        public static OfflineItemMergeAssets LoadDefault()
            => Resources.Load<OfflineItemMergeAssets>("ItemMerge/Native/OfflineItemMergeAssets")
                ?? throw new InvalidOperationException("Original merge UI assets are unavailable.");

        public ItemMergeViewData Data { get { EnsureLoaded(); return data; } }
        public IReadOnlyDictionary<string, string> Texts { get { EnsureLoaded(); return texts; } }
        public ItemMergeViewItem Item(int id)
        {
            EnsureLoaded();
            return items.TryGetValue(id, out var item) ? item
                : throw new InvalidOperationException("Original merge item definition is unbound: " + id);
        }
        public GameObject IconPrefab(int id)
        {
            var item = Item(id);
            return IdPrefab(id) ?? TypePrefab(item.ItemType);
        }
        public GameObject IdPrefab(int id)
        {
            EnsureLoaded();
            var entry = ItemOverrides.FirstOrDefault(row => row.Id == id);
            if (entry == null) return null;
            return entry.Prefab ? entry.Prefab
                : throw new InvalidOperationException("Original merge icon ID override is unbound: " + id);
        }
        public GameObject TypePrefab(int type)
        {
            EnsureLoaded();
            var entry = ItemTypes.FirstOrDefault(row => row.Id == type);
            var prefab = entry == null ? DefaultIconPrefab : entry.Prefab;
            return prefab ? prefab : throw new InvalidOperationException("Original merge icon type is unbound: " + type);
        }
        private void EnsureLoaded()
        {
            if (data != null) return;
            if (!Panel || !TargetDialog || !DefaultIconPrefab || !IconConfig || !Images || !Configuration
                || ItemTypes == null || ItemOverrides == null)
                throw new InvalidOperationException("Original merge resource bindings are incomplete.");
            var parsed = JsonUtility.FromJson<ItemMergeViewData>(Configuration.text);
            if (parsed == null || string.IsNullOrEmpty(parsed.Manifest) || parsed.Items == null
                || parsed.ShowCanMergeRedDotItemTypes == null || parsed.Texts == null)
                throw new InvalidOperationException("Original merge item/view inputs are incomplete.");
            items = parsed.Items.ToDictionary(row => row.ClassId);
            texts = parsed.Texts.ToDictionary(row => row.Key, row => row.Value);
            data = parsed;
        }
    }
}
