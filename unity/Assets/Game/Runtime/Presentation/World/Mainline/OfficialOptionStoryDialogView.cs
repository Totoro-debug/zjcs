using System;
using System.Collections.Generic;
using System.Globalization;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.WorldUI;

namespace Zjcs.Presentation.World
{
    public sealed class OfficialOptionStoryDialogView : MonoBehaviour
    {
        public TMP_Text titleText;
        public Image storyImage;
        public TMP_Text contentText;
        public TMP_Text optionTitleText;
        public Transform optionSlotContent;
        public Transform resultContent;
        public GameObject downArrowGo;
        public Button closeBtn;

        private readonly List<GameObject> spawnedOptions = new List<GameObject>();
        private readonly List<Button> optionButtons = new List<Button>();
        private GameObject awardPreviewGo;

        public IReadOnlyList<Button> OptionButtons => optionButtons;
        public Button CloseButton => closeBtn;

        public void Render(
            OfficialMap11WheelSteleCatalog catalog,
            OfficialMap11WheelSteleCatalog.StoryNode node,
            int selectedRecordIndex,
            bool isReview,
            IReadOnlyList<(Sprite itemSprite, Sprite qualitySprite, int count)> rewardItems,
            GameObject itemAwardIconPrefab,
            Action<int> onOptionSelected,
            Action onClose)
        {
            ClearDynamicContent();
            catalog.BindAllTexts(gameObject);

            catalog.SetLocalizedKey(titleText, node.titleKey);
            catalog.SetLocalizedKey(contentText, node.contentKey);
            if (storyImage != null)
            {
                Sprite img = node.imageSprite != null ? node.imageSprite : catalog.FindSteleSprite(node.imagePath);
                storyImage.sprite = img;
                storyImage.gameObject.SetActive(img != null);
            }
            if (downArrowGo != null) downArrowGo.SetActive(false);

            bool hasRecordChoice = selectedRecordIndex >= 0;
            if (optionTitleText != null)
            {
                string titleKey = hasRecordChoice ? "option_stroy_record_title" : node.optionTitleKey;
                optionTitleText.gameObject.SetActive(!string.IsNullOrEmpty(titleKey));
                if (!string.IsNullOrEmpty(titleKey))
                    catalog.SetLocalizedKey(optionTitleText, titleKey);
            }

            // Show award preview items on Award nodes unless in review mode.
            if (resultContent != null && node.nodeType == 1 && !isReview
                && rewardItems != null && rewardItems.Count > 0 && catalog.optionStoryAwardPreviewPrefab != null)
            {
                awardPreviewGo = Instantiate(catalog.optionStoryAwardPreviewPrefab, resultContent, false);
                awardPreviewGo.SetActive(true);
                Transform grid = awardPreviewGo.transform.Find("ViewPort/AwardGrid");
                if (grid != null && itemAwardIconPrefab != null)
                {
                    foreach (var reward in rewardItems)
                    {
                        var iconGo = Instantiate(itemAwardIconPrefab, grid, false);
                        iconGo.SetActive(true);
                        var layout = iconGo.GetComponent<LayoutElement>() ?? iconGo.AddComponent<LayoutElement>();
                        layout.preferredWidth = 110f;
                        layout.preferredHeight = 110f;
                        layout.minWidth = 110f;
                        layout.minHeight = 110f;
                        var iconRect = iconGo.transform as RectTransform;
                        if (iconRect != null && iconRect.sizeDelta.x > 120f)
                        {
                            float scale = 110f / iconRect.sizeDelta.x;
                            iconRect.localScale = new Vector3(scale, scale, 1f);
                        }
                        var worldIcon = iconGo.GetComponentInChildren<WorldItemIcon>(true);
                        if (worldIcon != null)
                        {
                            worldIcon.Init(reward.itemSprite, reward.qualitySprite,
                                reward.count.ToString(CultureInfo.InvariantCulture));
                            if (worldIcon.BottomGo != null) worldIcon.BottomGo.SetActive(false);
                        }
                    }
                }
                resultContent.gameObject.SetActive(true);
            }
            else if (resultContent != null)
            {
                resultContent.gameObject.SetActive(false);
            }

            if (optionSlotContent != null && node.options != null)
            {
                for (int i = 0; i < node.options.Length; i++)
                {
                    var opt = node.options[i];
                    if (isReview && opt.resultType == 3) // Hide GetAward in Review Mode
                        continue;

                    GameObject rowPrefab = SelectOptionPrefab(catalog, node.nodeType, opt.resultType, hasRecordChoice);
                    if (rowPrefab == null) continue;

                    GameObject row = Instantiate(rowPrefab, optionSlotContent, false);
                    row.SetActive(true);
                    spawnedOptions.Add(row);
                    catalog.BindAllTexts(row);

                    TMP_Text optTxt = row.transform.Find("Content/TextContent/Text")?.GetComponent<TMP_Text>();
                    catalog.SetLocalizedKey(optTxt, opt.textKey);

                    bool isRecordOption = opt.resultType == 2;
                    bool isSelectedOption = selectedRecordIndex == i;
                    bool interactable = true;

                    if (node.nodeType == 2) // Record node
                    {
                        if (hasRecordChoice)
                            interactable = !isRecordOption;
                        else
                            interactable = isRecordOption;
                    }

                    // Configure slider when Record option already chosen.
                    Transform sliderTr = row.transform.Find("Content/Slider");
                    if (sliderTr != null)
                    {
                        bool showSlider = hasRecordChoice && isRecordOption;
                        sliderTr.gameObject.SetActive(showSlider);
                        if (showSlider)
                        {
                            float pct = isSelectedOption ? 1f : 0f;
                            var slider = sliderTr.GetComponent<Slider>();
                            if (slider != null) slider.value = pct;
                            var filled = sliderTr.Find("Image")?.GetComponent<SlicedFilledImage>();
                            if (filled != null) filled.fillAmount = pct;
                            var pctTxt = sliderTr.Find("OptionPresent")?.GetComponent<TMP_Text>();
                            OfficialMap11WheelSteleCatalog.SetLiteralText(pctTxt, isSelectedOption ? "100%" : "0%");
                        }
                    }

                    // Toggle official Bg / BgDisable visual state.
                    Transform bgContent = row.transform.Find("Content/BgContent");
                    if (bgContent != null)
                    {
                        Transform bg = bgContent.Find("Bg");
                        Transform bgDisable = bgContent.Find("BgDisable");
                        Transform bgPress = bgContent.Find("BgPress");
                        if (bgPress != null) bgPress.gameObject.SetActive(false);
                        if (hasRecordChoice && isRecordOption)
                        {
                            if (bg != null) bg.gameObject.SetActive(isSelectedOption);
                            if (bgDisable != null) bgDisable.gameObject.SetActive(!isSelectedOption);
                        }
                        else
                        {
                            if (bg != null) bg.gameObject.SetActive(interactable);
                            if (bgDisable != null) bgDisable.gameObject.SetActive(!interactable);
                        }
                    }

                    var btn = row.GetComponent<Button>();
                    if (btn != null)
                    {
                        btn.interactable = interactable;
                        btn.onClick.RemoveAllListeners();
                        int capturedIndex = i;
                        if (onOptionSelected != null)
                            btn.onClick.AddListener(() => onOptionSelected(capturedIndex));
                        optionButtons.Add(btn);
                    }
                }
            }

            if (closeBtn != null)
            {
                closeBtn.onClick.RemoveAllListeners();
                if (onClose != null) closeBtn.onClick.AddListener(() => onClose());
            }
        }

        private static GameObject SelectOptionPrefab(
            OfficialMap11WheelSteleCatalog catalog, int nodeType, int optionResultType, bool isNodeSelected)
        {
            if (nodeType == 1)
                return catalog.optionStoryHighlightItemPrefab ?? catalog.optionStoryItemPrefab;
            if (isNodeSelected && nodeType == 2)
                return optionResultType == 2
                    ? (catalog.optionStoryRecordItemPrefab ?? catalog.optionStoryItemPrefab)
                    : (catalog.optionStoryRecordNormalItemPrefab ?? catalog.optionStoryItemPrefab);
            return catalog.optionStoryItemPrefab;
        }

        private void ClearDynamicContent()
        {
            foreach (var go in spawnedOptions)
            {
                if (go != null) Destroy(go);
            }
            spawnedOptions.Clear();
            optionButtons.Clear();
            if (awardPreviewGo != null)
            {
                Destroy(awardPreviewGo);
                awardPreviewGo = null;
            }
        }
    }
}
