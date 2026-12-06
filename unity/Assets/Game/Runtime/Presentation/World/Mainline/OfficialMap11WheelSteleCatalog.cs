using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using TMPro;
using UnityEngine;
using Zjcs.Official.WorldUI;

namespace Zjcs.Presentation.World
{
    public sealed class OfficialMap11WheelSteleCatalog : ScriptableObject
    {
        [Serializable]
        public sealed class WheelSlot
        {
            public int index;
            public int rewardRuleId;
            public int itemId;
            public int count;
            public int quality;
            public int weight;
        }

        [Serializable]
        public sealed class WheelConfig
        {
            public int placementId;
            public int wheelId;
            public int[] firstRewardIndexs;
            public int consumeItemId;
            public int consumeCount;
            public WheelSlot[] slots;
        }

        [Serializable]
        public sealed class StoryOption
        {
            public int optionId;
            public string storyName;
            public string textKey;
            public int resultType;
            public int param;
        }

        [Serializable]
        public sealed class StoryNode
        {
            public int id;
            public int nodeType;
            public int nodeParam;
            public string imagePath;
            public Sprite imageSprite;
            public string titleKey;
            public string contentKey;
            public string optionTitleKey;
            public StoryOption[] options;
        }

        [Serializable]
        public sealed class SteleReward
        {
            public int rewardRuleId;
            public int itemId;
            public float baseCount;
            public int subRankCountId;
            public int quality;
        }

        [Serializable]
        public sealed class SteleConfig
        {
            public int placementId;
            public int entityClassId;
            public int storyKey;
            public SteleReward[] rewards;
        }

        [Serializable]
        public sealed class IconEntry
        {
            public int entityClassId;
            public GameObject dialogIcon;
        }

        [Serializable]
        public sealed class ItemSpriteEntry
        {
            public int itemId;
            public Sprite sprite;
        }

        [Serializable]
        public sealed class SteleSpriteEntry
        {
            public string imagePath;
            public Sprite sprite;
        }

        [Serializable]
        public sealed class TextEntry
        {
            public string key;
            public string value;
        }

        public string manifest;
        public GameObject wheelGachaPanelPrefab;
        public GameObject stageEndTipPrefab;
        public GameObject optionStoryDialogPrefab;
        public GameObject optionStoryAwardPreviewPrefab;
        public GameObject optionStoryItemPrefab;
        public GameObject optionStoryHighlightItemPrefab;
        public GameObject optionStoryRecordItemPrefab;
        public GameObject optionStoryRecordNormalItemPrefab;
        public IconEntry[] dialogIcons;
        public ItemSpriteEntry[] itemSprites;
        public Sprite[] qualitySprites;
        public SteleSpriteEntry[] steleSprites;
        public WheelConfig[] wheels;
        public StoryNode[] storyNodes;
        public SteleConfig[] steles;
        public float[] subRankScales;
        public TextEntry[] texts;

        private Dictionary<string, string> textMap;

        public WheelConfig FindWheel(int placementId)
            => wheels?.FirstOrDefault(w => w != null && w.placementId == placementId);

        public SteleConfig FindStele(int placementId)
            => steles?.FirstOrDefault(s => s != null && s.placementId == placementId);

        public StoryNode FindStoryNode(int storyId)
            => storyNodes?.FirstOrDefault(n => n != null && n.id == storyId);

        public Sprite FindItemSprite(int itemId)
            => itemSprites?.FirstOrDefault(e => e != null && e.itemId == itemId)?.sprite;

        public Sprite FindQualitySprite(int quality)
        {
            int idx = quality - 1;
            if (qualitySprites == null || idx < 0 || idx >= qualitySprites.Length)
                return null;
            return qualitySprites[idx];
        }

        public Sprite FindSteleSprite(string imagePath)
        {
            if (string.IsNullOrEmpty(imagePath) || steleSprites == null) return null;
            return steleSprites.FirstOrDefault(e => e != null && e.imagePath == imagePath)?.sprite;
        }

        public int ScaleSteleRewardCount(SteleReward reward, int subRank)
        {
            if (reward == null) return 0;
            float count = reward.baseCount;
            if (reward.subRankCountId == 6 && subRankScales != null && subRankScales.Length > 0)
            {
                int idx = Mathf.Clamp(subRank, 0, subRankScales.Length - 1);
                count *= subRankScales[idx];
            }
            return Math.Max(1, (int)count);
        }

        public string Localize(string key)
        {
            if (string.IsNullOrEmpty(key)) return string.Empty;
            if (textMap == null)
            {
                textMap = new Dictionary<string, string>(StringComparer.Ordinal);
                if (texts != null)
                {
                    foreach (var entry in texts)
                    {
                        if (!string.IsNullOrEmpty(entry.key))
                            textMap[entry.key] = entry.value ?? string.Empty;
                    }
                }
            }
            return textMap.TryGetValue(key, out string value) ? value : key;
        }

        public string FormatNumber(long value) => value.ToString(CultureInfo.InvariantCulture);

        public void BindAllTexts(GameObject root)
        {
            if (root == null) return;
            foreach (var txt in root.GetComponentsInChildren<WorldMultiLanguageText>(true))
            {
                txt.Localizer = Localize;
                if (!string.IsNullOrEmpty(txt.myKey) && txt.myKey != "{0}")
                    txt.Refresh();
            }
        }

        public void SetLocalizedKey(TMP_Text tmp, string key)
        {
            if (tmp == null) return;
            var ml = tmp.GetComponent<WorldMultiLanguageText>();
            if (ml != null)
            {
                ml.Localizer = Localize;
                ml.SetKey(key);
            }
            else
            {
                tmp.text = Localize(key);
            }
        }

        public static void SetLiteralText(TMP_Text tmp, string value)
        {
            if (tmp == null) return;
            var ml = tmp.GetComponent<WorldMultiLanguageText>();
            if (ml != null)
                ml.myKey = string.Empty;
            tmp.text = value ?? string.Empty;
        }
    }
}
