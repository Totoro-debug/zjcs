using System;
using System.Collections.Generic;

namespace Zjcs.Official.World.NativeLabelUI
{
    public sealed class RegionStrengthDisplay<TDisplay> where TDisplay : struct, IConvertible
    {
        private Func<long> getRating;
        private Action<Action<long, long>> unsubscribe;
        private Func<IReadOnlyList<long>> getThresholds;
        private Action<int> setColor;

        public void Enable(Action bindDescription, Func<int> rankSuppression, StateSwitcher<bool> rankSwitcher,
            Func<TDisplay> displayType, StateSwitcher<TDisplay> displaySwitcher, Func<long> getRating,
            Action<Action<long, long>> subscribe, Action<Action<long, long>> unsubscribe,
            Func<IReadOnlyList<long>> getThresholds, Action<int> setColor)
        {
            bindDescription();
            rankSwitcher.SetState(rankSuppression() > 0);
            displaySwitcher.SetState(displayType());
            this.getRating = getRating;
            this.unsubscribe = unsubscribe;
            this.getThresholds = getThresholds;
            this.setColor = setColor;
            subscribe(OnCombatRatingChanged);
            Refresh();
        }

        public void Disable(Action releaseDescription)
        {
            ReleasePlayer();
            releaseDescription();
        }

        public void ReleasePlayer()
        {
            unsubscribe?.Invoke(OnCombatRatingChanged);
            unsubscribe = null;
            getRating = null;
            getThresholds = null;
            setColor = null;
        }

        private void OnCombatRatingChanged(long previous, long current) => Refresh();

        private void Refresh() =>
            setColor?.Invoke(RegionCombatRating.GetLevel(getRating(), getThresholds()));
    }

    public static class RegionCombatRating
    {
        public static int GetLevel(long combatRating, IReadOnlyList<long> thresholds)
        {
            if (thresholds == null) return 0;
            int index = 0;
            int count = thresholds.Count;
            while (index < count && combatRating >= thresholds[index]) index++;
            return count - index;
        }
    }
}
