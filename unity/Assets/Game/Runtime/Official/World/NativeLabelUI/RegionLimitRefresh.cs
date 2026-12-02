using System;
using System.Collections.Generic;
using System.Threading;
using Cysharp.Threading.Tasks;

namespace Zjcs.Official.World.NativeLabelUI
{
    public sealed class RegionLimitRefresh<TLimit> where TLimit : struct, Enum
    {
        private IDisposable provider;
        private TLimit providerLimit;

        public void Refresh(TLimit limit, Action<TLimit> publish,
            Func<TLimit, (IDisposable Provider, Action Start)> create)
        {
            if (provider != null && EqualityComparer<TLimit>.Default.Equals(limit, providerLimit)) return;
            publish(limit);
            provider?.Dispose();
            var replacement = create(limit);
            providerLimit = limit;
            // Providers can ask for a refresh synchronously during initialization.
            provider = replacement.Provider;
            replacement.Start?.Invoke();
        }

        public void Stop()
        {
            provider?.Dispose();
            provider = null;
        }
    }

    public sealed class RegionLevelRefresh : IDisposable
    {
        private Action<int> update;
        private Action refresh;
        private Action<Action<int>> unsubscribe;

        public void Start(Func<int> limitLevel, MultiLanguageText text, Action refresh,
            Action<Action<int>> subscribe, Action<Action<int>> unsubscribe)
        {
            this.unsubscribe = unsubscribe;
            this.refresh = refresh;
            update = _ =>
            {
                text.Format(limitLevel());
                this.refresh?.Invoke();
            };
            subscribe(update);
            update(0);
        }

        public void Dispose()
        {
            if (update == null) return;
            refresh = null;
            unsubscribe(update);
            update = null;
            unsubscribe = null;
        }
    }

    public sealed class RegionUnlockTimeRefresh : IDisposable
    {
        private CancellationTokenSource wait;
        private Action refresh;
        private Action stopCountdown;

        public void Start(Func<DateTime> unlockTime, Func<DateTime> now, Action<DateTime> showCountdown,
            Action stopCountdown, Action refresh)
        {
            this.refresh = refresh;
            this.stopCountdown = stopCountdown;
            showCountdown(unlockTime());
            wait = new CancellationTokenSource();
            WaitForUnlock(unlockTime(), now, wait.Token).Forget();
        }

        private async UniTask WaitForUnlock(DateTime unlockTime, Func<DateTime> now, CancellationToken token)
        {
            while (now() < unlockTime)
                await UniTask.WaitForSeconds(1, false, PlayerLoopTiming.Update, token);
            refresh?.Invoke();
        }

        public void Dispose()
        {
            refresh = null;
            wait?.Cancel();
            wait?.Dispose();
            wait = null;
            stopCountdown?.Invoke();
            stopCountdown = null;
        }
    }
}
