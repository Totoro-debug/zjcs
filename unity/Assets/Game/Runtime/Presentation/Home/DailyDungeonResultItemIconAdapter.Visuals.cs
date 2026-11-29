using System;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.WorldUI;

namespace Zjcs.Presentation.Home
{
    public sealed partial class DailyDungeonResultItemIconAdapter : MonoBehaviour
    {
        public const string ResourcePath = "Dungeons/UI/ItemIcon";

        internal void ConfigureVisuals(Sprite iconSprite, Sprite qualitySprite, int itemType,
            long count, bool showCount, bool canOverlap = true)
        {
            Transform itemIcon = FindItemIconRoot(transform);
            Transform content = FindPath(itemIcon, "Content");
            Image quality = FindPath(content, "QualityImg")?.GetComponent<Image>();
            Image icon = FindPath(content, "mask/icon")?.GetComponent<Image>();
            Transform countRoot = FindPath(content, "BgCountText");
            TMP_Text countText = FindPath(content, "BgCountText/CountText")?.GetComponent<TMP_Text>();
            var countLanguage = countText ? countText.GetComponent<WorldMultiLanguageText>() : null;
            if (quality == null || icon == null || countRoot == null || countLanguage == null)
                throw new InvalidOperationException("Official daily dungeon item icon bindings are incomplete.");

            quality.sprite = qualitySprite;
            quality.enabled = quality.sprite != null;
            icon.sprite = iconSprite;
            if (icon.sprite == null)
                throw new InvalidOperationException("Official daily dungeon reward icon is missing.");
            icon.enabled = icon.sprite != null;
            icon.preserveAspect = true;

            showCount = showCount && count > 1 && canOverlap
                && itemType != (int)Zjcs.Official.HomeAwardUI.ItemType.RandomReward;
            countRoot.gameObject.SetActive(showCount);
            countLanguage.SetKey("{0}", showCount ? count.ToString() : string.Empty);
            Transform bottomText = FindPath(content, "BottomText");
            if (bottomText != null) bottomText.gameObject.SetActive(false);

            foreach (Button button in itemIcon.GetComponentsInChildren<Button>(true))
                button.interactable = false;
        }

        private static Transform FindItemIconRoot(Transform source)
        {
            for (Transform current = source; current != null; current = current.parent)
                if (FindPath(current, "Content") != null) return current;
            throw new InvalidOperationException("Official daily dungeon item icon root is missing.");
        }

        private static Transform FindPath(Transform root, string path)
        {
            if (root == null || string.IsNullOrEmpty(path)) return null;
            return root.Find(path);
        }
    }
}
