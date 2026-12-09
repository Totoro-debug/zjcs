using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Official.ItemDetailUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;

namespace Zjcs.Offline.CookingUI
{
    // The scene retains the shared native quality/gradient and resource owners.
    // Only the selected cooking catalog, metadata and formula sources differ.
    public sealed class OfflineCookingItemDetailBindings : IItemDetailBindings, IItemDetailQualityBindings
    {
        private readonly OfflineCookingAssets assets;
        private readonly OfflineCookingDetailConfiguration configuration;
        private readonly IItemDetailBindings common;
        private readonly IItemDetailQualityBindings quality;
        private readonly IProfessionImageResourceLoader images;
        private readonly OfflineCookingFormulaSources sources;
        private readonly Func<int, OfflineCookingFormulaSources.Source, ItemDetailSource> sourceOwner;
        private readonly Func<GameObject, Transform, GameObject> instantiate;
        private readonly Action<GameObject> close;
        public IProfessionItemIconContext Items { get; }
        public OfflineCookingItemDetailBindings(OfflineCookingAssets assets, OfflineCookingDetailConfiguration configuration,
            IItemDetailBindings common, IProfessionItemIconContext items, IProfessionImageResourceLoader images,
            OfflineCookingFormulaSources sources, Func<int, OfflineCookingFormulaSources.Source, ItemDetailSource> sourceOwner,
            Func<GameObject, Transform, GameObject> instantiate, Action<GameObject> close)
        {
            this.assets = assets ? assets : throw new ArgumentNullException(nameof(assets));
            this.configuration = configuration ?? throw new ArgumentNullException(nameof(configuration));
            this.common = common ?? throw new ArgumentNullException(nameof(common));
            quality = common as IItemDetailQualityBindings ?? throw new ArgumentException("Bind the shared original quality-gradient owner.");
            Items = items ?? throw new ArgumentNullException(nameof(items)); this.images = images ?? throw new ArgumentNullException(nameof(images));
            this.sources = sources ?? throw new ArgumentNullException(nameof(sources)); this.sourceOwner = sourceOwner ?? throw new ArgumentNullException(nameof(sourceOwner));
            this.instantiate = instantiate ?? throw new ArgumentNullException(nameof(instantiate)); this.close = close ?? throw new ArgumentNullException(nameof(close));
        }
        public ItemDetailDefinition Detail(int id)
        {
            var row = configuration.Item(id);
            return new ItemDetailDefinition { Info = assets.Item(id), NameKey = row.NameKey, TypeKey = row.TypeKey,
                DescriptionKey = row.DescriptionKey, FunctionDescriptionKey = row.FunctionDescriptionKey,
                ShowPlayerItemCount = row.ShowPlayerItemCount, ShowUseDetail = row.ShowUseDetail,
                IsCountLimit = row.IsCountLimit, MaxCount = row.MaxCount, HasOutputAdditionGroup = row.HasOutputAdditionGroup,
                IsCookingMaterial = assets.Item(id).ItemType == (int)Zjcs.Official.TreasurePanelData.ItemType.CookingMaterial };
        }
        public bool ContainsText(string key) => key != null && (configuration.Texts.ContainsKey(key) || assets.Texts.ContainsKey(key) || common.ContainsText(key));
        public Sprite LoadSprite(string address)
        {
            string path = address.StartsWith("Assets/", StringComparison.Ordinal) ? address : "Assets/Image/" + address;
            using var operation = images.LoadAsset<Sprite>(path);
            return operation.Result ? operation.Result : common.LoadSprite(address);
        }
        public Sprite QualityBackground(Quality value, bool small) => common.QualityBackground(value, small);
        public Color QualityTextColor(Quality value) => common.QualityTextColor(value);
        public void SetQualityText(WorldMultiLanguageText text, Quality value) => quality.SetQualityText(text, value);
        public IReadOnlyList<ItemDetailSource> Sources(int id)
        {
            return sources.Get(id).Select(source => {
                var value = sourceOwner(id, source) ?? throw new InvalidOperationException("Bind every original formula source owner before showing it: " + id);
                if ((int)value.Type != source.Type) throw new InvalidOperationException("Preserve the original formula source type.");
                return value;
            }).ToArray();
        }
        public GameObject InstantiateUi(GameObject prefab, Transform parent) => instantiate(prefab, parent);
        public void Close(GameObject root) => close(root);
    }
}
