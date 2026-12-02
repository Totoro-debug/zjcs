using System;

namespace Zjcs.Offline.Progression
{
    // The scene supplies its actual local-season owner; null means that feature is not implemented.
    public sealed class OfflineArenaRewardSeason
    {
        readonly Func<int?> localSeason;
        readonly Func<int> mappedPlayerSeason;
        public OfflineArenaRewardSeason(Func<int?> localSeason, Func<int> mappedPlayerSeason)
        {
            this.localSeason = localSeason ?? throw new ArgumentNullException(nameof(localSeason));
            this.mappedPlayerSeason = mappedPlayerSeason ?? throw new ArgumentNullException(nameof(mappedPlayerSeason));
        }
        public int Current
        {
            get
            {
                int? local = localSeason();
                if (local.HasValue) return local.Value;
                int mapped = mappedPlayerSeason();
                // The original rank mapper returns -1 when no personal season exists; the arena uses 0 for no reward season.
                return mapped < 0 ? 0 : mapped;
            }
        }
    }
}
