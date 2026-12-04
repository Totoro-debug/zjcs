using System;
using UnityEngine;

namespace Zjcs.Offline.HomeAirship
{
    // Resources and language values only. Activity availability belongs to its owner.
    public sealed class OfflineHomeAirshipBannerAssets : ScriptableObject
    {
        [Serializable] private sealed class Image { public string Path; public Sprite Sprite; }
        [Serializable] private sealed class Title { public string Key, Text; }
        [SerializeField] private Image[] mImages;
        [SerializeField] private Title[] mTitles;
        [SerializeField] private string[] mMissingTitleKeys;

        public static OfflineHomeAirshipBannerAssets LoadDefault()
            => Resources.Load<OfflineHomeAirshipBannerAssets>("Home/Airship/BannerAssets")
                ?? throw new InvalidOperationException("Original Airship banner resources are unavailable.");

        public Sprite FindLanguageSprite(string path)
        {
            foreach (var image in mImages) if (image.Path == path) return image.Sprite;
            return null;
        }
        public bool TryGetTitle(string key, out string text)
        {
            foreach (var title in mTitles) if (title.Key == key) { text = title.Text; return true; }
            text = null; return false;
        }
        public bool IsMissingTitle(string key) => Array.IndexOf(mMissingTitleKeys, key) >= 0;
    }
}
