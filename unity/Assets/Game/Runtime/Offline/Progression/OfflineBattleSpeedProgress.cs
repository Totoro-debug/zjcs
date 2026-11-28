using System;

namespace Zjcs.Offline.Progression
{
    [Serializable]
    public sealed class OfflineBattleSpeedProgress
    {
        public bool Clicked;
        public float MaximumMultiplier;
    }

    // User-confirmed local policy; these writes are not attributed to the server.
    public static class OfflineBattleSpeedHistory
    {
        public static ProgressionResult RecordSuccessfulSwitch(OfflineMainlineProgressSession profile,
            float multiplier)
        {
            if(profile==null)throw new ArgumentNullException(nameof(profile));
            if(float.IsNaN(multiplier) || float.IsInfinity(multiplier) || multiplier<=0)
                throw new ArgumentOutOfRangeException(nameof(multiplier));
            return profile.ApplyCharacterMutationIfChanged(player=>
            {
                var progress=player.BattleSpeed;
                if(progress==null || float.IsNaN(progress.MaximumMultiplier)
                    || float.IsInfinity(progress.MaximumMultiplier) || progress.MaximumMultiplier<0)
                    throw new InvalidOperationException("The local battle speed history is invalid.");
                bool changed=!progress.Clicked || multiplier>progress.MaximumMultiplier;
                if(!changed)return false;
                progress.Clicked=true;
                progress.MaximumMultiplier=Math.Max(progress.MaximumMultiplier,multiplier);
                return true;
            });
        }
    }
}
