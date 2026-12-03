using System;
using System.Collections;
using UnityEngine;

namespace Zjcs.Official.World.NativeLabelUI
{
    public sealed class RegionCountdown
    {
        private readonly MonoBehaviour owner;
        private readonly Func<DateTime> now;
        private readonly Func<DateTime, double> remaining;
        private readonly Action<TimeSpan> refresh;
        private readonly Action<bool> setVisible;
        private DateTime endTime;
        private float refreshInterval;
        private WaitForSeconds wait;
        private Action completed;
        private Action releaseClock;
        private bool stopped;

        public RegionCountdown(MonoBehaviour owner, Func<DateTime> now, Func<DateTime, double> remaining,
            Action<TimeSpan> refresh, Action<bool> setVisible)
        {
            this.owner = owner;
            this.now = now;
            this.remaining = remaining;
            this.refresh = refresh;
            this.setVisible = setVisible;
        }

        public void Initialize(DateTime endTime, float refreshInterval, Action completed)
        {
            this.endTime = endTime;
            this.refreshInterval = refreshInterval;
            this.completed = completed;
            stopped = false;
        }

        public void StartTimer()
        {
            owner.StopAllCoroutines();
            if (owner.isActiveAndEnabled) owner.StartCoroutine(Run());
        }

        private IEnumerator Run()
        {
            wait ??= new WaitForSeconds(refreshInterval);
            while (!(now() > endTime))
            {
                Refresh(TimeSpan.FromSeconds(Mathf.FloorToInt((float)remaining(endTime))));
                yield return wait;
            }
            Refresh(TimeSpan.Zero);
            completed?.Invoke();
        }

        private void Refresh(TimeSpan value)
        {
            if (!stopped) refresh(value);
        }

        public void SetCustomText(Action setText)
        {
            Stop();
            setVisible(true);
            setText();
        }

        public void Stop(bool inactiveText = true)
        {
            stopped = true;
            owner.StopAllCoroutines();
            if (inactiveText) setVisible(false);
        }

        public void Enable(Action<Action<long>> subscribe, Action<Action<long>> unsubscribe)
        {
            subscribe(OnClockChanged);
            releaseClock = () => unsubscribe(OnClockChanged);
            if (!stopped) setVisible(true);
            if (now() >= endTime) Refresh(TimeSpan.Zero);
            else StartTimer();
        }

        public void Disable()
        {
            owner.StopAllCoroutines();
            releaseClock?.Invoke();
            releaseClock = null;
        }

        private void OnClockChanged(long tick)
        {
            if (!stopped) StartTimer();
        }
    }
}
