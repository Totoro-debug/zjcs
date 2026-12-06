using System;
using System.Collections.Generic;
using System.Linq;
using TMPro;
using UnityEngine;
using Zjcs.Official.MapTracking;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Offline.HomeCurrencyUI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;

namespace Zjcs.Offline.World.MapTracking
{
    public sealed class MapTrackingUiResources : ITrackingResources, IDisposable
    {
        readonly MapTrackingNativeAssets assets;
        readonly Dictionary<string, string> words;
        readonly List<IDisposable> scopes = new List<IDisposable>();
        readonly HashSet<GameObject> bound = new HashSet<GameObject>();
        readonly OfflinePartnerUiSoundScope sounds;
        readonly TMP_FontAsset languageFont;
        public IProfessionImageResourceLoader Images { get; }
        public Action<GameObject> BindAdditional { get; set; }
        public MapTrackingUiResources(MapTrackingNativeAssets assets, Action<AudioClip, GameObject> playSound = null, TMP_FontAsset languageFont = null)
        {
            this.assets = assets ? assets : throw new ArgumentNullException(nameof(assets));
            this.languageFont=languageFont;
            words = assets.Texts.ToDictionary(row => row.Key, row => row.Value, StringComparer.Ordinal);
            var catalog = ScriptableObject.CreateInstance<OfflineProfessionImageCatalog>();
            var rows = OfflineHomeCurrencyAssets.LoadDefault().images.Entries.ToList();
            foreach (var resource in assets.Resources)
            {
                string prefix = resource.Asset is Sprite ? "Assets/Image/" : "Assets/Prefabs/";
                foreach (string path in new[] { resource.Path, prefix + resource.Path })
                    if (rows.All(row => row.Path != path)) rows.Add(new OfflineProfessionImageCatalog.Entry {
                        Path = path, AssetGuid = "map-tracking:" + path, Asset = resource.Asset });
            }
            catalog.Entries = rows.GroupBy(row => row.AssetGuid).Select(group => group.First()).ToArray();
            try { Images = new OfflineProfessionImageResourceLoader(catalog); }
            finally { UnityEngine.Object.Destroy(catalog); }
            sounds = new OfflinePartnerUiSoundScope(id => assets.Sounds?.FirstOrDefault(sound => sound.EventId == id)?.Clip, playSound);
        }
        public string Text(string key) => key == null ? string.Empty : words.TryGetValue(key, out var value) ? value : key;
        public IProfessionAssetOperation<Sprite> LoadSprite(string address) => Images.LoadAsset<Sprite>(address ?? string.Empty);
        public IProfessionAssetOperation<GameObject> LoadPrefab(string address) => Images.LoadAsset<GameObject>(address ?? string.Empty);
        public void Bind(GameObject root)
        {
            if (!bound.Add(root)) return;
            scopes.Add(OfflineUiBindingModule.Register(root.transform, new OfflineUiBindings {
                Localize = Text, Images = _ => Images, Pool = (scope, prefab, parent, world) => Create(prefab, parent, world) }));
            if(languageFont) foreach(var text in root.GetComponentsInChildren<TMP_Text>(true)) text.font=languageFont;
            foreach (var text in root.GetComponentsInChildren<WorldMultiLanguageText>(true))
            {
                text.Localizer = Text;
                var font = text.GetComponent<TMP_Text>()?.font;
                if (font) text.FontProvider = () => font;
            }
            foreach (var progress in root.GetComponentsInChildren<WorldItemProgress>(true))
                progress.Compact = count => CultureNumberArg.Compact(count).ToString();
            BindAdditional?.Invoke(root);
        }
        public GameObject Create(GameObject prefab, Transform parent, bool world = false)
        {
            var staging = new GameObject("Inactive tracking UI factory"); staging.SetActive(false);
            try
            {
                var root = UnityEngine.Object.Instantiate(prefab, staging.transform, false);
                root.SetActive(false); Bind(root);
                root.transform.SetParent(parent, world); root.SetActive(true); return root;
            }
            finally { UnityEngine.Object.Destroy(staging); }
        }
        public void Dispose()
        {
            foreach (var scope in scopes) scope.Dispose(); scopes.Clear();
            bound.Clear();
            BindAdditional = null;
            sounds.Dispose();
        }
    }
}
