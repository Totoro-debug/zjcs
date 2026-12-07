using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.ProfessionUI
{
    // Original ItemIconManager/ConfigPool selection, reset and recycle order,
    // shared by local windows with different verified item/parser catalogs.
    public class OfflineNativeMaterialIcons : IProfessionMaterialServices, IDisposable
    {
        private readonly Func<int, IProfessionItemInfo> readItem;
        private readonly Func<IProfessionItemInfo, int> itemType;
        private readonly Func<int, GameObject> typePrefab, idPrefab;
        private readonly Transform root;
        private readonly Func<GameObject, Transform, bool, bool, GameObject> instantiate;
        private readonly Color lightRed;
        private readonly Dictionary<string, GameObjectPool<ItemIcon>> pools = new Dictionary<string, GameObjectPool<ItemIcon>>();
        private readonly Dictionary<string, RectTransform> defaults = new Dictionary<string, RectTransform>();
        public ItemIconConfig IconConfig { get; }

        public OfflineNativeMaterialIcons(ItemIconConfig config, Func<int, IProfessionItemInfo> readItem,
            Func<IProfessionItemInfo, int> itemType, Func<int, GameObject> typePrefab, Func<int, GameObject> idPrefab,
            Transform root, Func<GameObject, Transform, bool, bool, GameObject> instantiate, Color lightRed)
        {
            IconConfig = config ? config : throw new ArgumentNullException(nameof(config));
            this.readItem = readItem ?? throw new ArgumentNullException(nameof(readItem));
            this.itemType = itemType ?? throw new ArgumentNullException(nameof(itemType));
            this.typePrefab = typePrefab ?? throw new ArgumentNullException(nameof(typePrefab));
            this.idPrefab = idPrefab ?? throw new ArgumentNullException(nameof(idPrefab));
            this.root = root ? root : throw new ArgumentNullException(nameof(root));
            this.instantiate = instantiate ?? throw new ArgumentNullException(nameof(instantiate));
            this.lightRed = lightRed;
        }
        private GameObjectPool<ItemIcon> Pool(int type)
        {
            var prefab = typePrefab(type); string key = prefab.name;
            if (!pools.TryGetValue(key, out var pool))
                pools.Add(key, pool = new GameObjectPool<ItemIcon>(root,
                    (parent, unused, active) => instantiate(prefab, parent, false, active), key));
            return pool;
        }
        public ItemIcon GetIcon(int id, Transform parent)
        {
            var info = readItem(id) ?? throw new FormatException("Unknown original material: " + id);
            var special = idPrefab(id);
            ItemIcon icon;
            if (special) icon = instantiate(special, parent, true, true).GetComponent<ItemIcon>();
            else {
                int type = itemType(info);
                icon = Pool(type).Borrow(parent, true); icon.SetUIGray(false);
                string key = typePrefab(type).name;
                if (icon.transform is RectTransform rect) {
                    if (defaults.TryGetValue(key, out var saved)) Copy(rect, saved);
                    else {
                        saved = new GameObject("Original default " + key, typeof(RectTransform)).GetComponent<RectTransform>();
                        saved.SetParent(root, false); Copy(saved, rect); defaults.Add(key, saved);
                    }
                }
            }
            return icon.Init(info);
        }
        private static void Copy(RectTransform target, RectTransform source)
        {
            target.pivot = source.pivot; target.sizeDelta = source.sizeDelta; target.anchorMax = source.anchorMax; target.anchorMin = source.anchorMin;
            target.anchoredPosition = source.anchoredPosition; target.localScale = source.localScale;
            target.localRotation = source.localRotation; target.localPosition = source.localPosition;
        }
        public void RecycleIcon(ItemIcon icon)
        {
            if (!icon) { Debug.LogWarning("尝试回收一个已经为null的Icon"); return; }
            Pool(icon.myInfo == null ? 0 : itemType(icon.myInfo)).Return(icon);
        }
        public string GetItemNameKey(int id) => "item_" + id + "_name";
        public object DecorateLack(object value) => new Lack(value, (Color32)lightRed);
        private sealed class Lack
        {
            private readonly object value;
            private readonly Color32 color;
            public Lack(object value, Color32 color) { this.value = value; this.color = color; }
            public override string ToString() => "<color=#" + ColorUtility.ToHtmlStringRGBA(color) + ">" + value + "</color>";
        }
        public void Dispose()
        {
            foreach (var pool in pools.Values) pool.Destory();
            pools.Clear();
            foreach (var rect in defaults.Values) if (rect) UnityEngine.Object.Destroy(rect.gameObject);
            defaults.Clear();
        }
    }
}
