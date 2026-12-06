using System;
using System.Collections.Generic;
using System.Globalization;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.WorldUI;

namespace Zjcs.Presentation.World
{
    public enum OfficialMap11GateKind
    {
        Rank = 0,
        CombatRating = 1,
        PropStandard = 2,
        SubmitItem = 3,
    }

    public sealed class OfficialMap11GateCatalog : ScriptableObject
    {
        [Serializable]
        public struct OffsetCell
        {
            public int x;
            public int y;
            public int groundType;
        }

        [Serializable]
        public sealed class GateRule
        {
            public int placementId;
            public int entityClassId;
            public int region;
            public int regionLevel;
            public int regionSubRank;
            public int gridX;
            public int gridY;
            public OfficialMap11GateKind gateKind;
            public int targetLevel;
            public int targetSubRank;
            public int levelNumberId;
            public int targetCombatRating;
            public int propType;
            public int propertyStandard;
            public int costItemId;
            public int costItemAmount;
            public OffsetCell[] baseBodyCells;
            public OffsetCell[] blockedBodyCells;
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
        public sealed class TextEntry
        {
            public string key;
            public string value;
        }

        public string manifest;
        public Sprite mapBackgroundSprite;
        public Sprite item320Sprite;
        public ItemSpriteEntry[] itemSprites;
        public GateRule[] rules;
        public IconEntry[] dialogIcons;
        public TextEntry[] texts;

        private Dictionary<string, string> textLookup;

        public GateRule FindRule(int placementId)
        {
            if (rules == null) return null;
            for (int i = 0; i < rules.Length; i++)
                if (rules[i] != null && rules[i].placementId == placementId)
                    return rules[i];
            return null;
        }

        public GameObject FindDialogIcon(int entityClassId)
        {
            if (dialogIcons == null) return null;
            for (int i = 0; i < dialogIcons.Length; i++)
                if (dialogIcons[i] != null && dialogIcons[i].entityClassId == entityClassId)
                    return dialogIcons[i].dialogIcon;
            return null;
        }

        public Sprite FindItemSprite(int itemId)
        {
            if (itemSprites != null)
                for (int i = 0; i < itemSprites.Length; i++)
                    if (itemSprites[i] != null && itemSprites[i].itemId == itemId && itemSprites[i].sprite != null)
                        return itemSprites[i].sprite;
            return item320Sprite;
        }

        public string Localize(string key)
        {
            if (string.IsNullOrEmpty(key)) return string.Empty;
            if (textLookup == null)
            {
                textLookup = new Dictionary<string, string>(StringComparer.Ordinal);
                if (texts != null)
                    for (int i = 0; i < texts.Length; i++)
                        if (texts[i] != null && !string.IsNullOrEmpty(texts[i].key))
                            textLookup[texts[i].key] = texts[i].value ?? texts[i].key;
            }
            return textLookup.TryGetValue(key, out string value) ? value : key;
        }
    }

    internal static class OfficialMap11GateUiHelper
    {
        private const string EnoughHex = "3F9E4A";
        private const string LackHex = "E45249";

        public static string ColorHex(bool met) => met ? EnoughHex : LackHex;

        public static void BindLocalization(GameObject root, OfficialMap11GateCatalog catalog)
        {
            if (root == null || catalog == null) return;
            TMP_FontAsset font = Resources.Load<TMP_FontAsset>("Combat/FZY4K-Dynamic");
            foreach (var txt in root.GetComponentsInChildren<WorldMultiLanguageText>(true))
            {
                txt.Localizer = catalog.Localize;
                if (font != null) txt.FontProvider = () => font;
                txt.Refresh();
            }
        }

        public static void BindStageVisuals(
            OfficialMap11GateCatalog catalog,
            int entityClassId,
            WorldMultiLanguageText stageName,
            Image stageIcon,
            Image bgIcon,
            Transform iconSlot,
            WorldMultiLanguageText funcDesc,
            GameObject[] inactiveSections,
            ref GameObject iconInstance)
        {
            if (stageName != null) stageName.SetKey($"entity_{entityClassId}_name");
            if (stageIcon != null) stageIcon.gameObject.SetActive(false);
            if (bgIcon != null && catalog.mapBackgroundSprite != null)
                bgIcon.sprite = catalog.mapBackgroundSprite;
            if (funcDesc != null) funcDesc.SetKey($"entity_{entityClassId}_funcdesc");
            if (inactiveSections != null)
                for (int i = 0; i < inactiveSections.Length; i++)
                    if (inactiveSections[i] != null)
                        inactiveSections[i].SetActive(false);

            if (iconInstance != null)
            {
                UnityEngine.Object.Destroy(iconInstance);
                iconInstance = null;
            }
            if (iconSlot != null)
            {
                var prefab = catalog.FindDialogIcon(entityClassId);
                if (prefab != null)
                    iconInstance = UnityEngine.Object.Instantiate(prefab, iconSlot, false);
            }
        }

        private static readonly string[] SubRankEnumNames =
        {
            "None", "Norank",
            "Blackiron1", "Blackiron2", "Blackiron3",
            "Bronze1", "Bronze2", "Bronze3",
            "Silver1", "Silver2", "Silver3",
            "Gold1", "Gold2", "Gold3",
            "Saint1", "Saint2", "Saint3",
            "Legend1", "Legend2", "Legend3",
            "Angel1", "Angel2", "Angel3",
            "Godtouched1_1", "Godtouched1_2", "Godtouched1_3",
            "Godtouched2_1", "Godtouched2_2", "Godtouched2_3",
            "Godtouched3_1", "Godtouched3_2", "Godtouched3_3",
            "Demigod1_1", "Demigod1_2", "Demigod1_3",
            "Demigod2_1", "Demigod2_2", "Demigod2_3",
            "Demigod3_1", "Demigod3_2", "Demigod3_3",
            "Stargod1_1", "Stargod1_2", "Stargod1_3",
        };

        public static string SubRankKey(int subRankValue)
        {
            string name = subRankValue >= 0 && subRankValue < SubRankEnumNames.Length
                ? SubRankEnumNames[subRankValue]
                : subRankValue.ToString(CultureInfo.InvariantCulture);
            return "SubRank." + name;
        }

        public static string FormatNumber(long value)
        {
            if (value >= 100000000L)
                return (value / 100000000d).ToString("0.##", CultureInfo.InvariantCulture) + "亿";
            if (value >= 10000L)
                return (value / 10000d).ToString("0.##", CultureInfo.InvariantCulture) + "万";
            return value.ToString(CultureInfo.InvariantCulture);
        }
    }
}
