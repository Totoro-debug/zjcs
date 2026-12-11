using System;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Offline.HomeTaskUI;
using Zjcs.Offline.ProfessionUI;

namespace Zjcs.Presentation.Home
{
    // Scene-owned bindings for the existing original treasure windows. The
    // reward icons reuse the same native item pools as the city task windows.
    public sealed class OfflineHomeTreasureAssets : ScriptableObject
    {
        public TextAsset GiftItems;
        public OfflineProfessionImageCatalog Images;
        public OfflineProfessionAudioCatalog Audio;
        public static OfflineHomeTreasureAssets LoadDefault()
        {
            var result = Resources.Load<OfflineHomeTreasureAssets>("Treasure/NativeHome/OfflineHomeTreasureAssets");
            if (!result || !result.GiftItems || !result.Images || !result.Audio)
                throw new InvalidOperationException("Original home treasure window bindings are unavailable.");
            return result;
        }
        public OfflineHomeTaskItemAssets CreateRewardItems(out TextAsset data, out OfflineProfessionImageCatalog images)
        {
            var original = OfflineHomeTaskItemAssets.LoadDefault();
            var merged = JObject.Parse(original.Data.text); var gifts = JObject.Parse(GiftItems.text);
            if (string.IsNullOrEmpty((string)merged["manifest"]) || string.IsNullOrEmpty((string)gifts["manifest"]))
                throw new InvalidOperationException("The native item catalogs belong to different official inputs.");
            var items = (JArray)merged["items"];
            foreach (var item in gifts["items"]) {
                var existing = items.FirstOrDefault(row => (int)row["ClassId"] == (int)item["ClassId"]);
                if (existing != null && !JToken.DeepEquals(existing, item))
                    throw new InvalidOperationException("Original item definitions differ between city windows.");
                if (existing == null) items.Add(item.DeepClone());
            }
            foreach (var word in ((JObject)gifts["texts"]).Properties()) {
                var existing = merged["texts"][word.Name];
                if (existing != null && !JToken.DeepEquals(existing, word.Value))
                    throw new InvalidOperationException("Original city item translations differ.");
                merged["texts"][word.Name] = word.Value.DeepClone();
            }
            data = new TextAsset(merged.ToString());
            images = CreateInstance<OfflineProfessionImageCatalog>();
            images.Entries = original.Images.Entries.Concat(Images.Entries)
                .GroupBy(row => row.AssetGuid).Select(group => group.First()).ToArray();
            var result = CreateInstance<OfflineHomeTaskItemAssets>();
            result.Data = data; result.Images = images;
            result.DefaultPrefab = original.DefaultPrefab; result.PiecePrefab = original.PiecePrefab;
            result.IconConfig = original.IconConfig; result.AttachmentConfig = original.AttachmentConfig;
            return result;
        }
    }
}
