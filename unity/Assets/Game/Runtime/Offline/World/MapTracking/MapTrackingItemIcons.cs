using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.MapTracking;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Offline.HomeCurrencyUI;

namespace Zjcs.Offline.World.MapTracking
{
    // The source manager chooses DefPrefab for the resource item types verified
    // by the asset receipt. Pool reset and Init remain on the original ItemIcon.
    public sealed class MapTrackingItemIcons : ITrackingItemIcons, IProfessionItemIconContext,
        IProfessionItemPlayer, IProfessionItemColors, IDisposable
    {
        readonly SharedMapTrackingFacts facts;
        readonly ITrackingPanelPlayer player;
        readonly MapTrackingUiResources ui;
        readonly OfflineHomeCurrencyAssets currency;
        readonly ItemIconAttachmentManager attachments;
        readonly GameObject root;
        readonly GameObjectPool<ItemIcon> pool;
        RectTransform defaults;
        readonly Action<ProfessionItemSoundSwitch, GameObject> soundSwitch;
        readonly Action<int, long> popup;
        public MapTrackingItemIcons(Transform parent, MapTrackingNativeAssets assets, SharedMapTrackingFacts facts,
            ITrackingPanelPlayer player, MapTrackingUiResources ui,
            Action<ProfessionItemSoundSwitch, GameObject> soundSwitch, Action<int, long> popup)
        {
            this.facts = facts; this.player = player; this.ui = ui;
            this.soundSwitch = soundSwitch; this.popup = popup;
            currency = OfflineHomeCurrencyAssets.LoadDefault();
            root = new GameObject("Original tracking item icon pool", typeof(RectTransform)); root.transform.SetParent(parent, false);
            attachments = new ItemIconAttachmentManager(ui.Images, () => currency.attachmentConfig, new GAction());
            pool = new GameObjectPool<ItemIcon>(root.transform, (slot, _, active) => {
                var clone = ui.Create(assets.ItemIconPrefab, slot);
                var icon = clone.GetComponent<ItemIcon>(); icon.Bind(this);
                foreach (var attachment in clone.GetComponentsInChildren<ItemIconAttachment>(true)) attachment.Bind(attachments);
                clone.SetActive(active); return clone;
            }, "OriginalTrackingItemIconDefault");
            player.OnItemCountUpdate += ItemUpdated;
        }
        public ItemIcon GetIcon(int id, Transform slot)
        {
            var icon = pool.Borrow(slot, true);
            icon.SetUIGray(false);
            if (icon.transform is RectTransform rect)
            {
                if (defaults) Copy(rect, defaults);
                else
                {
                    defaults = new GameObject("Original tracking icon defaults", typeof(RectTransform)).GetComponent<RectTransform>();
                    defaults.SetParent(root.transform, false); Copy(defaults, rect);
                }
            }
            return icon.Init(GetItemInfo(id));
        }
        static void Copy(RectTransform target, RectTransform source)
        {
            target.pivot = source.pivot; target.sizeDelta = source.sizeDelta;
            target.anchorMax = source.anchorMax; target.anchorMin = source.anchorMin;
            target.anchoredPosition = source.anchoredPosition; target.localScale = source.localScale;
            target.localRotation = source.localRotation; target.localPosition = source.localPosition;
        }
        public void RecycleIcon(ItemIcon icon) { if (icon) pool.Return(icon); }
        public ItemIconConfig Config => currency.iconConfig;
        public UnityEngine.Object GrayConfig => null;
        public IProfessionItemColors Colors => this;
        public IProfessionItemPlayer Player => this;
        public IProfessionItemInfo GetItemInfo(int id) => new Info(SharedMapTrackingFacts.Call(facts.Parser("ItemInfo"), "Get", id));
        public object Compact(long count) => CultureNumberArg.Compact(count);
        public object CultureText(string key) => ui.Text(key);
        public string GetItemNameKey(int id) => "item_" + id + "_name";
        public bool TryGetSourceData(int id, out IReadOnlyList<IProfessionItemSource> sources)
            => throw new InvalidOperationException("Tracking icons have no source-hint request; use the owning item-detail source service.");
        public bool CanMerge(int id, bool recursion) => throw new InvalidOperationException("Use the owning item-merge service.");
        public object GetLocationInfos(int id) => SharedMapTrackingFacts.Call(facts.Parser("ItemEntityLocationInfo"), "Get", id);
        public void SetUIGray(UnityEngine.Object config, GameObject target, bool gray)
            => throw new InvalidOperationException("Bind a gray configuration before requesting gray tracking icons.");
        public void SetSoundSwitch(ProfessionItemSoundSwitch value, GameObject emitter)
        { if (value?.WwiseObjectReference) soundSwitch(value, emitter); }
        public GameObject Instantiate(GameObject prefab, Transform parent, EUIInstantiateFlag flag = EUIInstantiateFlag.All)
        {
            var clone = ui.Create(prefab, parent);
            if ((flag & EUIInstantiateFlag.Position) != 0) clone.transform.localPosition = Vector3.zero;
            if ((flag & EUIInstantiateFlag.Rotation) != 0) clone.transform.localRotation = Quaternion.identity;
            if ((flag & EUIInstantiateFlag.Scale) != 0) clone.transform.localScale = Vector3.one;
            return clone;
        }
        public void InstantiateAsync(string path, Transform parent, Action<GameObject> callback)
        { using (var handle = ui.LoadPrefab(path)) callback(ui.Create(handle.Result, parent)); }
        public void PopupInfoDialog(IProfessionItemData data, IWindowOperator owner, long required, Action<GameObject> callback) => popup(data.Id, required);
        public void PopupInfoDialog(IProfessionItemInfo info, IWindowOperator owner, long required, Action<GameObject> callback) => popup(info.ClassId, required);
        public long GetItemAmount(int id) => player.GetItemAmount(id);
        public event Action<IProfessionItemData, long, object> OnItemCountUpdate;
        void ItemUpdated(TrackingPlayerItem item, long previous, object source)
            => OnItemCountUpdate?.Invoke(new Item(item.Id, GetItemAmount(item.Id), GetItemInfo(item.Id)), previous, source);
        public bool CanGetItemFromMapLocation(object location) => throw new InvalidOperationException("Use the owning map source navigation service.");
        public Color Green => currency.Green;
        public Color White => currency.White;
        public Color LightRed => currency.LightRed;
        public Color GetTextColor(ThemeColorType theme, ColorType type) => currency.TextColor(theme, type);
        sealed class Info : IProfessionItemInfo
        {
            readonly object row;
            public Info(object row) { this.row = row ?? throw new ArgumentNullException(nameof(row)); }
            public int ClassId => (int)SharedMapTrackingFacts.Get(row, "ClassId");
            public string Icon => (string)SharedMapTrackingFacts.Get(row, "Icon");
            public string IconEffect => (string)SharedMapTrackingFacts.Get(row, "IconEffect");
            public Quality Quality => (Quality)Convert.ToInt32(SharedMapTrackingFacts.Get(row, "Quality"));
            public bool CanOverlap => (bool)SharedMapTrackingFacts.Get(row, "CanOverlap");
            public object GetFakeIcon() => null;
        }
        sealed class Item : IProfessionItemData
        {
            public Item(int id, long count, IProfessionItemInfo info) { Id = id; Count = count; Info = info; }
            public int Id { get; } public long Count { get; } public IProfessionItemInfo Info { get; }
            public Quality GetQuality() => Info.Quality;
            public bool CanExpire() => false;
        }
        public void Dispose()
        {
            player.OnItemCountUpdate -= ItemUpdated;
            pool.Release(); pool.Destory(); attachments.Dispose();
            if (root) UnityEngine.Object.Destroy(root);
            OnItemCountUpdate = null;
        }
    }
}
