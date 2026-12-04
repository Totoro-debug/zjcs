using UnityEngine;
using Zjcs.Offline.HomeAirshipUI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeHudView
    {
        internal OfflineHomeAirshipIntroductions CreateAirshipIntroductions(IProfessionAppearanceUIAssetManager materials)
            => new OfflineHomeAirshipIntroductions(nativeCurrencyWindows, materials,
                Resources.Load<OfflineHomeAirshipIntroductionAssets>("HomeAirship/IntroductionAssets"));
    }
}
