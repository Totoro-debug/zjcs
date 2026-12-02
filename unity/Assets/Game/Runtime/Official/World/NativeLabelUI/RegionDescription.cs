using System;
using System.Collections.Generic;
using UnityEngine;

namespace Zjcs.Official.World.NativeLabelUI
{
    public enum RegionDescriptionState
    {
        None,
        Public,
        PrivateNoLimit,
        PrivateLimitIsMet,
        PrivateLimitNotMet
    }

    public sealed class RegionDescription
    {
        private int mapId;
        private int region;
        private Action releasePlayer;
        private Action releaseLimit;
        private Func<bool> isPublic, hasLimit, isLimited;
        private Action<RegionDescriptionState> show;
        private bool listensForLimit;

        public void Start(int mapId, int region, Func<bool> isPublic, Func<bool> hasLimit, Func<bool> isLimited,
            Action<RegionDescriptionState> show, Action startLimit, Action releaseLimit,
            Action subscribePlayer, Action releasePlayer, Action subscribeLimit, Action unsubscribeLimit)
        {
            Release();
            this.mapId = mapId;
            this.region = region;
            this.isPublic = isPublic;
            this.hasLimit = hasLimit;
            this.isLimited = isLimited;
            this.show = show;
            this.releasePlayer = releasePlayer;
            this.releaseLimit = () =>
            {
                RemoveLimitListener(unsubscribeLimit);
                releaseLimit();
            };
            subscribePlayer();
            if (isLimited())
            {
                listensForLimit = true;
                subscribeLimit();
            }
            startLimit();
            Refresh();
        }

        public void Release()
        {
            releasePlayer?.Invoke();
            releaseLimit?.Invoke();
            releasePlayer = null;
            releaseLimit = null;
            isPublic = null;
            hasLimit = null;
            isLimited = null;
            show = null;
        }

        public void OnMapStatusChanged(int changedMap, int changedRegion)
        {
            if (changedMap == mapId && changedRegion == region) Refresh();
        }

        public void OnLimitChanged(Action unsubscribeLimit)
        {
            if (show == null) return;
            if (!isLimited()) RemoveLimitListener(unsubscribeLimit);
            Refresh();
        }

        private void RemoveLimitListener(Action unsubscribeLimit)
        {
            if (!listensForLimit) return;
            listensForLimit = false;
            unsubscribeLimit();
        }

        public void Refresh()
        {
            if (show == null) return;
            if (isPublic()) show(RegionDescriptionState.Public);
            else if (!hasLimit()) show(RegionDescriptionState.PrivateNoLimit);
            else show(isLimited() ? RegionDescriptionState.PrivateLimitNotMet : RegionDescriptionState.PrivateLimitIsMet);
        }
    }

    public static class RegionDescriptionText
    {
        public static void SetHeader(IEnumerable<MultiLanguageText> names, string nameKey, MultiLanguageText levelText,
            int level, MultiLanguageText ratingText, Func<object> compactRating)
        {
            foreach (var name in names) name.SetKey(nameKey);
            SetStats(levelText, level, ratingText, compactRating);
        }

        public static void SetStats(MultiLanguageText levelText, int level,
            MultiLanguageText ratingText, Func<object> compactRating)
        {
            if (levelText) levelText.Format(level);
            if (ratingText) ratingText.Format(compactRating());
        }

        public static void RefreshDetails(GameObject slot, bool member, Func<bool> isPrivate)
        {
            if (!slot) return;
            bool show = !member && isPrivate();
            if (slot.activeSelf != show) slot.SetActive(show);
        }

        public static void RefreshProgress(IReadOnlyList<MultiLanguageText> texts, Func<int> progress,
            Func<bool> isPublic, Action stopProgressUpdates)
        {
            if (texts == null || texts.Count == 0) return;
            int percent = progress();
            if (isPublic()) percent = 1;
            if ((float)percent / 10000f >= 1f) stopProgressUpdates();

            string value = (percent / 100).ToString();
            foreach (var text in texts) text.Format(value);
        }
    }
}
