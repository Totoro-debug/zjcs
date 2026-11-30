using Zjcs.Offline.Home;
using Zjcs.Offline.Progression;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeHudView
    {
        OfflineHomeBedAwards bedAwards;
        OfflineHomeBedAwards GetBedAwards()
            => bedAwards ?? (bedAwards = new OfflineHomeBedAwards(host, canvas, PostPartnerPromptSound,
                new[] { OfflineFruitTreeService.RewardItemId },
                UnityEngine.Resources.Load<Zjcs.Offline.ProfessionUI.OfflineProfessionImageCatalog>("Home/InitialMainlineRewardImages")
                    ?? throw new System.InvalidOperationException("Original initial reward images are unavailable.")));
        internal void ShowHomeAward(int itemId, long count)
            => GetBedAwards().Show(itemId, count);
        internal void ShowBedAward(OfflineHomeCollectedReward reward)
        {
            GetBedAwards().Show(reward);
        }
    }
}
