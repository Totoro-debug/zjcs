using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.GachaUI;
using Zjcs.Official.ItemDetailUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeLabelUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Official.WorldUI;

namespace Zjcs.Presentation.Home
{
    // Shared presentation of verified ordinary item definitions. Every source row
    // must have its real scene owner before the dialog can open.
    internal class OfflineNativeItemDetails : IItemDetailBindings, IItemDetailQualityBindings
    {
        [Serializable] private sealed class Item : IProfessionItemInfo
        {
            public int ClassId, Quality, ItemType;
            public string RawIcon, IconEffect, NameKey, DescriptionKey, FunctionDescriptionKey, TypeKey;
            public bool CanOverlap, ShowPlayerItemCount, ShowUseDetail;
            int IProfessionItemInfo.ClassId => ClassId;
            Quality IProfessionItemInfo.Quality => (Quality)Quality;
            public string Icon => RawIcon;
            string IProfessionItemInfo.IconEffect => IconEffect;
            bool IProfessionItemInfo.CanOverlap => CanOverlap;
            public object GetFakeIcon() => null;
        }
        [Serializable] private sealed class Text { public string Key, Value; }
        [Serializable] internal sealed class Source { public int Type, BlockCondition; public string Parameter; }
        [Serializable] private sealed class SourceRecord { public int ItemId; public Source[] Rows; }
        [Serializable] private sealed class Data { public string manifest; public Item[] Items; public Text[] Texts; public int[] VerifiedSourceFreeItems; public SourceRecord[] VerifiedSources; }
        [Serializable] private sealed class UiText { public string key, text; }
        [Serializable] private sealed class UiTexts { public UiText[] texts; }
        [Serializable] private sealed class ColorValue { public Color Color; public int EnableGradient; public WorldNativeGradientData GradientColor; }
        [Serializable] private sealed class ColorList { public int ThemeColorType; public int[] TypeList; public ColorValue[] TextColors; }
        [Serializable] private sealed class ColorConfig { public ColorList[] TextColorLists; }
        [Serializable] private sealed class Palette { public ColorConfig QualityColorConfig; }
        [Serializable] private sealed class UiRules { public string manifest; public Palette global_colors; }
        private readonly Dictionary<int, Item> items;
        private readonly Dictionary<string, string> texts;
        private readonly Dictionary<string, Sprite> extraImages;
        private readonly HashSet<int> sourceFree;
        private readonly Palette colors;
        private readonly WorldTextReplacer replacer;
        private readonly IProfessionImageResourceLoader images;
        private readonly Dictionary<int, SourceRecord> sourceRecords;
        private readonly Func<int, Source, ItemDetailSource> sourceOwner;
        private readonly Func<GameObject, Transform, GameObject> instantiate;
        private readonly Action<GameObject> close;
        private readonly Func<string, string> fallbackText;
        internal readonly OfficialPetItemDetailAssetCatalog Assets;
        public IProfessionItemIconContext Items { get; }

        internal OfflineNativeItemDetails(string resource, IProfessionItemIconContext items, IProfessionImageResourceLoader images,
            Func<GameObject, Transform, GameObject> instantiate, Action<GameObject> close, Func<string, string> fallbackText,
            Func<int, Source, ItemDetailSource> sourceOwner = null)
        {
            Items = items ?? throw new ArgumentNullException(nameof(items));
            this.images = images ?? throw new ArgumentNullException(nameof(images));
            this.instantiate = instantiate ?? throw new ArgumentNullException(nameof(instantiate));
            this.close = close ?? throw new ArgumentNullException(nameof(close));
            this.fallbackText = fallbackText ?? throw new ArgumentNullException(nameof(fallbackText));
            this.sourceOwner = sourceOwner;
            Assets = OfficialPetItemDetailAssetCatalog.LoadDefault();
            var imageCatalog = Resources.Load<Zjcs.Offline.ProfessionUI.OfflineProfessionImageCatalog>("Home/IncomeItemDetailImages");
            if (!imageCatalog) throw new InvalidOperationException("Original ordinary detail images are unbound.");
            extraImages = imageCatalog.Entries.ToDictionary(row => row.Path, row => row.Asset as Sprite);
            var asset = Resources.Load<TextAsset>(resource);
            var data = asset ? JsonUtility.FromJson<Data>(asset.text) : null;
            var ui = JsonUtility.FromJson<UiRules>(Assets.Rules.text);
            if (data == null || string.IsNullOrEmpty(data.manifest) || ui.manifest != data.manifest
                || data.Items == null || data.Texts == null || data.VerifiedSourceFreeItems == null
                || data.VerifiedSources == null || data.VerifiedSources.Any(row => row == null || row.Rows == null)
                || ui.global_colors?.QualityColorConfig == null)
                throw new InvalidOperationException("The selected ordinary detail inputs are unbound.");
            this.items = data.Items.ToDictionary(row => row.ClassId);
            sourceFree = new HashSet<int>(data.VerifiedSourceFreeItems);
            sourceRecords = data.VerifiedSources.ToDictionary(row => row.ItemId);
            colors = ui.global_colors;
            texts = JsonUtility.FromJson<UiTexts>(Assets.Texts.text).texts.ToDictionary(row => row.key, row => row.text);
            foreach (var row in data.Texts) texts[row.Key] = row.Value;
            replacer = new WorldTextReplacer(RawText);
        }

        internal IEnumerable<int> ItemIds => items.Keys;
        internal IReadOnlyList<Source> SourceRows(int id) => sourceRecords.TryGetValue(id, out var row)
            ? row.Rows : throw new InvalidOperationException("Original ordinary item sources are absent: " + id);
        internal bool CanOpen(int id) => items.ContainsKey(id) && (sourceFree.Contains(id) || TrySources(id) != null);
        internal string Localize(string key) => replacer.ReplaceText(RawText(key));
        private string RawText(string key) => key != null && texts.TryGetValue(key, out string value) ? value : fallbackText(key);
        public bool ContainsText(string key) => key != null && texts.ContainsKey(key);
        public ItemDetailDefinition Detail(int id)
        {
            var row = items.TryGetValue(id, out var item) ? item : throw new InvalidOperationException("Original ordinary detail item is absent: " + id);
            return new ItemDetailDefinition { Info = row, NameKey = row.NameKey, TypeKey = row.TypeKey,
                DescriptionKey = row.DescriptionKey, FunctionDescriptionKey = row.FunctionDescriptionKey,
                ShowPlayerItemCount = row.ShowPlayerItemCount, ShowUseDetail = row.ShowUseDetail };
        }
        public Sprite LoadSprite(string address)
        {
            string path = address.StartsWith("Assets/", StringComparison.Ordinal) ? address : "Assets/Image/" + address;
            if (extraImages.TryGetValue(path, out var sprite) && sprite) return sprite;
            var entry = Assets.Images.FirstOrDefault(row => row.path == path && row.asset is Sprite);
            if (entry != null) return (Sprite)entry.asset;
            using var operation = images.LoadAsset<Sprite>(path);
            return operation.Result ? operation.Result : throw new InvalidOperationException("Original ordinary detail sprite is unbound: " + path);
        }
        public Sprite QualityBackground(Quality quality, bool small)
            => LoadSprite("UI/ItemDetailDialog/Img" + quality + "_PopUps" + (small ? "_Small" : ""));
        private ColorValue QualityColor(Quality quality)
        {
            var list = colors.QualityColorConfig.TextColorLists.Single(row => row.ThemeColorType == (int)ThemeColorType.Normal);
            int index = Array.IndexOf(list.TypeList, (int)quality);
            return index >= 0 ? list.TextColors[index] : throw new InvalidOperationException("Original ordinary detail quality is unbound: " + quality);
        }
        public Color QualityTextColor(Quality quality) => QualityColor(quality).Color;
        public void SetQualityText(WorldMultiLanguageText text, Quality quality)
        {
            text.SetKey("Quality." + quality);
            var color = QualityColor(quality);
            var gradient = text.GetComponent<Zjcs.Official.World.NativeLabelUI.TMPColorGradient>();
            if (color.EnableGradient != 0) {
                if (gradient) { gradient.enabled = true; gradient.SetGradientColor(color.GradientColor.Value()); }
            }
            else { if (gradient) gradient.enabled = false; text.Color = color.Color; }
        }
        public IReadOnlyList<ItemDetailSource> Sources(int id)
        {
            Detail(id);
            if (sourceFree.Contains(id)) return Array.Empty<ItemDetailSource>();
            return TrySources(id) ?? throw new InvalidOperationException("Bind every original ordinary item source before opening: " + id);
        }
        private IReadOnlyList<ItemDetailSource> TrySources(int id)
        {
            if (sourceOwner == null || !sourceRecords.TryGetValue(id, out var record)) return null;
            var result = new List<ItemDetailSource>(record.Rows.Length);
            foreach (var row in record.Rows) {
                var source = sourceOwner(id, row);
                if (source == null) return null;
                result.Add(source);
            }
            return result;
        }
        public GameObject InstantiateUi(GameObject prefab, Transform parent)
        {
            var root = instantiate(prefab, parent);
            foreach (var text in root.GetComponentsInChildren<WorldMultiLanguageText>(true)) text.Localizer = Localize;
            return root;
        }
        public void Close(GameObject window) => close(window);
    }
}
