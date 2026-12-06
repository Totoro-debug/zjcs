using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.WorldUI;

namespace Zjcs.Presentation.World
{
    public sealed class OfficialWheelGachaDialogView : MonoBehaviour
    {
        [Serializable]
        public sealed class SlotBinding
        {
            public GameObject root;
            public Image qualityBg;
            public Image icon;
            public GameObject fakeIcon;
            public GameObject countBgGo;
            public TMP_Text countText;
            public GameObject nullPrizeMask;
            public GameObject selectImg;
            public Image selectLightWhite;
            public GameObject selectLightMulti;
            public GameObject bottomTextGo;
            public Button slotButton;
        }

        public SlotBinding[] slots = Array.Empty<SlotBinding>();
        public Transform centerGear;
        public GameObject centerIconNull;
        public Image centerIcon;
        public GameObject centerEffectGo;
        public GameObject gachaBtnGo;
        public Button gachaBtn;
        public TMP_Text gachaBtnLabel;
        public GameObject moneyContent;
        public Image costItemIcon;
        public TMP_Text costText;
        public Color enoughColor = new Color(1f, 0.98039216f, 0.92941177f, 1f);
        public Color lackColor = new Color(0.96862745f, 0.32156864f, 0.21568628f, 1f);
        public GameObject levelUpMark;
        public GameObject redDot;
        public GameObject newMark;
        public GameObject tipTextGo;
        public TMP_Text tipText;
        public GameObject rotateTipGo;
        public Toggle skipToggle;
        public GameObject skipUnselectImg;
        public GameObject skipSelectedImg;
        public Button returnBtn;
        public Color[] selectedQualityColors = Array.Empty<Color>();

        private Coroutine spinRoutine;
        private bool isSpinning;

        public bool IsSpinning => isSpinning;

        private void OnDisable()
        {
            StopSpin();
        }

        public void StopSpin()
        {
            if (spinRoutine != null)
            {
                StopCoroutine(spinRoutine);
                spinRoutine = null;
            }
            isSpinning = false;
        }

        public void Show(
            OfficialMap11WheelSteleCatalog catalog,
            OfficialMap11WheelSteleCatalog.WheelConfig wheel,
            HashSet<int> drawnIndices,
            bool isFirstSpin,
            long ticketCount,
            bool skipAnim,
            Action onSpinClick,
            Action<bool> onSkipChanged,
            Action onCloseClick)
        {
            StopSpin();
            catalog.BindAllTexts(gameObject);

            if (centerGear != null) centerGear.localRotation = Quaternion.identity;
            if (centerIconNull != null) centerIconNull.SetActive(true);
            if (centerIcon != null) centerIcon.gameObject.SetActive(false);
            if (centerEffectGo != null) centerEffectGo.SetActive(false);
            if (rotateTipGo != null) rotateTipGo.SetActive(false);
            if (levelUpMark != null) levelUpMark.SetActive(false);
            if (redDot != null) redDot.SetActive(false);
            if (newMark != null) newMark.SetActive(false);

            int slotCount = Math.Min(slots.Length, wheel.slots?.Length ?? 0);
            bool hasRestPrize = false;
            for (int i = 0; i < slotCount; i++)
            {
                var s = wheel.slots[i];
                var b = slots[i];
                bool isDrawn = drawnIndices != null && drawnIndices.Contains(s.index);
                if (!isDrawn) hasRestPrize = true;

                if (b.fakeIcon != null) b.fakeIcon.SetActive(false);
                if (b.bottomTextGo != null) b.bottomTextGo.SetActive(false);
                if (b.qualityBg != null) b.qualityBg.sprite = catalog.FindQualitySprite(s.quality);
                if (b.icon != null)
                {
                    b.icon.sprite = catalog.FindItemSprite(s.itemId);
                    b.icon.enabled = b.icon.sprite != null;
                }
                if (b.countBgGo != null) b.countBgGo.SetActive(s.count > 1);
                OfficialMap11WheelSteleCatalog.SetLiteralText(b.countText, s.count.ToString(CultureInfo.InvariantCulture));
                if (b.nullPrizeMask != null) b.nullPrizeMask.SetActive(isDrawn);
                ApplySlotSelection(b, s.quality, false);
            }

            if (tipTextGo != null) tipTextGo.SetActive(!hasRestPrize);
            catalog.SetLocalizedKey(tipText, "ui_award_use_out");

            if (gachaBtnGo != null) gachaBtnGo.SetActive(hasRestPrize);
            if (hasRestPrize)
            {
                bool free = isFirstSpin || wheel.consumeItemId <= 0 || wheel.consumeCount <= 0;
                if (moneyContent != null) moneyContent.SetActive(!free);
                catalog.SetLocalizedKey(gachaBtnLabel, free ? "ui_no_consume_gacha" : "ui_wheel_gacha");
                if (!free)
                {
                    if (costItemIcon != null) costItemIcon.sprite = catalog.FindItemSprite(wheel.consumeItemId);
                    if (costText != null)
                    {
                        OfficialMap11WheelSteleCatalog.SetLiteralText(
                            costText, wheel.consumeCount.ToString(CultureInfo.InvariantCulture));
                        costText.color = ticketCount >= wheel.consumeCount ? enoughColor : lackColor;
                    }
                }
            }

            if (gachaBtn != null)
            {
                gachaBtn.interactable = true;
                gachaBtn.onClick.RemoveAllListeners();
                if (onSpinClick != null) gachaBtn.onClick.AddListener(() => { if (!isSpinning) onSpinClick(); });
            }

            if (skipToggle != null)
            {
                skipToggle.onValueChanged.RemoveAllListeners();
                skipToggle.isOn = skipAnim;
                SyncSkipVisual(skipAnim);
                skipToggle.onValueChanged.AddListener(val =>
                {
                    SyncSkipVisual(val);
                    onSkipChanged?.Invoke(val);
                });
            }

            if (returnBtn != null)
            {
                returnBtn.onClick.RemoveAllListeners();
                if (onCloseClick != null) returnBtn.onClick.AddListener(() => onCloseClick());
            }
        }

        public void SyncSkipVisual(bool isOn)
        {
            if (skipSelectedImg != null) skipSelectedImg.SetActive(isOn);
            if (skipUnselectImg != null) skipUnselectImg.SetActive(!isOn);
        }

        public void PlaySpinResult(
            int targetSlotIndex,
            bool skipAnim,
            OfficialMap11WheelSteleCatalog catalog,
            OfficialMap11WheelSteleCatalog.WheelSlot slotData,
            Action onCompleted)
        {
            StopSpin();
            isSpinning = true;
            if (gachaBtn != null) gachaBtn.interactable = false;
            if (rotateTipGo != null) rotateTipGo.SetActive(true);
            if (centerIconNull != null) centerIconNull.SetActive(false);
            if (centerIcon != null)
            {
                centerIcon.gameObject.SetActive(true);
                centerIcon.sprite = catalog.FindItemSprite(slotData.itemId);
            }

            if (skipAnim)
            {
                HighlightOnly(targetSlotIndex, slotData.quality);
                if (centerEffectGo != null) centerEffectGo.SetActive(true);
                if (rotateTipGo != null) rotateTipGo.SetActive(false);
                isSpinning = false;
                if (gachaBtn != null) gachaBtn.interactable = true;
                onCompleted?.Invoke();
                return;
            }

            spinRoutine = StartCoroutine(SpinRoutine(targetSlotIndex, catalog, slotData, onCompleted));
        }

        private IEnumerator SpinRoutine(
            int targetSlotIndex,
            OfficialMap11WheelSteleCatalog catalog,
            OfficialMap11WheelSteleCatalog.WheelSlot slotData,
            Action onCompleted)
        {
            int count = slots.Length;
            int totalSteps = count + targetSlotIndex + 1;
            int curIdx = 0;
            for (int step = 0; step < totalSteps; step++)
            {
                curIdx = step % count;
                HighlightOnly(curIdx, curIdx == targetSlotIndex ? slotData.quality : 1);
                if (centerGear != null) centerGear.Rotate(0f, 0f, -18f);
                if (centerIcon != null && catalog.wheels != null)
                    centerIcon.sprite = slots[curIdx].icon != null ? slots[curIdx].icon.sprite : centerIcon.sprite;
                float t = (float)step / Math.Max(1, totalSteps - 1);
                float delay = Mathf.Lerp(0.02f, 0.08f, t * t);
                yield return new WaitForSecondsRealtime(delay);
            }

            HighlightOnly(targetSlotIndex, slotData.quality);
            if (centerIcon != null) centerIcon.sprite = catalog.FindItemSprite(slotData.itemId);
            if (centerEffectGo != null) centerEffectGo.SetActive(true);
            if (rotateTipGo != null) rotateTipGo.SetActive(false);
            yield return new WaitForSecondsRealtime(0.15f);

            isSpinning = false;
            spinRoutine = null;
            if (gachaBtn != null) gachaBtn.interactable = true;
            onCompleted?.Invoke();
        }

        private void HighlightOnly(int activeIndex, int quality)
        {
            for (int i = 0; i < slots.Length; i++)
                ApplySlotSelection(slots[i], quality, i == activeIndex);
        }

        private void ApplySlotSelection(SlotBinding b, int quality, bool selected)
        {
            if (b.selectImg != null) b.selectImg.SetActive(selected);
            if (!selected) return;
            bool rainbow = quality >= 7;
            if (b.selectLightMulti != null) b.selectLightMulti.SetActive(rainbow);
            if (b.selectLightWhite != null)
            {
                b.selectLightWhite.gameObject.SetActive(!rainbow);
                int cIdx = Mathf.Clamp(quality - 1, 0, Math.Max(0, selectedQualityColors.Length - 1));
                if (selectedQualityColors.Length > 0)
                    b.selectLightWhite.color = selectedQualityColors[cIdx];
            }
        }
    }
}
