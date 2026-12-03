using System.Collections.Generic;
using UnityEngine;
using Zjcs.Offline.HomeAirship;
using Zjcs.Official.HomeFurniture;
using Zjcs.Official.HomeUI;
using Zjcs.Official.WorldUI;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeFeatureRuntime
    {
        internal sealed partial class NativeFurniture
        {
            private OfflineHomeAirshipFurnitureServices airshipServices;
            private readonly List<AirShipBanner> unboundAirshipBanners = new List<AirShipBanner>();

            private void InstallAirship(GameObject root)
            {
                var furnitureList = root.GetComponentsInChildren<AirshipFurniture>(true);
                if (furnitureList.Length == 0) return;
                var assets = OfflineHomeAirshipAssets.LoadDefault();
                foreach (var furniture in furnitureList)
                {
                    if (airshipServices == null)
                    {
                        airshipServices = new OfflineHomeAirshipFurnitureServices(this,
                            assets.UnrepairedBackground, assets.RepairedBackground,
                            () => home.hud.IsClosedByNetworkPolicy((int)EFurniture.Airship));
                    }
                    furniture.AirshipServices = airshipServices;
                }
                foreach (var text in root.GetComponentsInChildren<WorldMultiLanguageText>(true))
                    text.Localizer = key => key == "ui_airship_notice_ui" ? assets.UnlockNotice : LocalizeUiText(key);
                // Activate this independent feature only when its real activity
                // and window owners are connected. No empty activity surrogate.
                foreach (var banner in root.GetComponentsInChildren<AirShipBanner>(true))
                {
                    banner.enabled = false;
                    banner.gameObject.SetActive(false);
                    unboundAirshipBanners.Add(banner);
                }
            }

            private void RefreshAirshipActivityAvailability()
            {
                // Original furniture state switches can activate this separate
                // feature again. Keep unavailable activity UI gated after those
                // switches, while retaining its authored hierarchy and assets.
                for (int i = unboundAirshipBanners.Count - 1; i >= 0; i--)
                {
                    var banner = unboundAirshipBanners[i];
                    if (!banner) { unboundAirshipBanners.RemoveAt(i); continue; }
                    banner.enabled = false;
                    if (banner.gameObject.activeSelf) banner.gameObject.SetActive(false);
                }
            }
        }
    }
}
