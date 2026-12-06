using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.HomeAirship;
using Zjcs.Offline.HomeAirshipUI;
using Zjcs.Official.HomeFurniture;
using Zjcs.Official.HomeUI;
using Zjcs.Official.WorldUI;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeFeatureRuntime
    {
        internal sealed partial class NativeFurniture
        {
            private sealed class AirshipActivityBinding
            {
                public AirShipBanner Banner;
                public OfflineHomeAirshipActivitySource Activities;
            }
            private OfflineHomeAirshipFurnitureServices airshipServices;
            private OfflineHomeAirshipIntroductions airshipIntroductions;
            private OfflineHomeAirshipBannerAssets airshipBannerAssets;
            private readonly List<AirshipActivityBinding> airshipActivityBindings = new List<AirshipActivityBinding>();
            private bool AirshipPresentationsReleased => (airshipIntroductions==null||airshipIntroductions.Released)
                &&airshipActivityBindings.All(value=>value.Activities.Released);
            private string AirshipText(string key)
            {
                if(key=="ui_airship_notice_ui")return OfflineHomeAirshipAssets.LoadDefault().UnlockNotice;
                if(airshipIntroductions.TryGetText(key,out string text)||airshipBannerAssets.TryGetTitle(key,out text))return text;
                return LocalizeUiText(key);
            }
            private void InstallAirship(GameObject root)
            {
                var furnitureList=root.GetComponentsInChildren<AirshipFurniture>(true);
                if(furnitureList.Length==0)return;
                var assets=OfflineHomeAirshipAssets.LoadDefault();
                if(airshipIntroductions==null)
                {
                    airshipIntroductions=home.hud.CreateAirshipIntroductions(materials);
                    airshipBannerAssets=OfflineHomeAirshipBannerAssets.LoadDefault();
                }
                if(airshipServices==null)airshipServices=new OfflineHomeAirshipFurnitureServices(this,
                    assets.UnrepairedBackground,assets.RepairedBackground,
                    ()=>home.hud.IsClosedByNetworkPolicy((int)EFurniture.Airship));
                foreach(var furniture in furnitureList)furniture.AirshipServices=airshipServices;
                foreach(var text in root.GetComponentsInChildren<WorldMultiLanguageText>(true))text.Localizer=AirshipText;
                foreach(var banner in root.GetComponentsInChildren<AirShipBanner>(true))
                {
                    var activities=new OfflineHomeAirshipActivitySource(airshipIntroductions,
                        OfflineHomeAirshipConfiguration.LoadDefault(),airshipBannerAssets, home.hud.NativeActivityData,
                        home.hud.OpenNativeRebateActivity, home.hud.NativeRebateText);
                    banner.BannerServices=new OfflineHomeAirshipServices(this,this,activities,
                        assets.UnrepairedBackground,assets.RepairedBackground,
                        ()=>home.hud.IsClosedByNetworkPolicy((int)EFurniture.Airship));
                    banner.enabled=activities.Entries().Any();
                    if(!banner.enabled)banner.gameObject.SetActive(false);
                    airshipActivityBindings.Add(new AirshipActivityBinding{Banner=banner,Activities=activities});
                }
            }
            private void RefreshAirshipActivityAvailability()
            {
                foreach(var binding in airshipActivityBindings)
                {
                    if(!binding.Banner)continue;
                    bool available=binding.Activities.Entries().Any();
                    binding.Banner.enabled=available;
                    // The selected native prefab authors its billboard Touch inactive.
                    // Permanent local introductions enable that same target after repair.
                    bool interactive=available&&binding.Banner.BannerServices.HasAirship&&binding.Banner.IsShowingActivity;
                    foreach(var target in binding.Banner.TouchObjects)
                        if(target&&target.activeSelf!=interactive)target.SetActive(interactive);
                    if(!available&&binding.Banner.gameObject.activeSelf)binding.Banner.gameObject.SetActive(false);
                }
            }
            private void DisposeAirshipPresentations()
            {
                airshipIntroductions?.Dispose();
                foreach(var binding in airshipActivityBindings)binding.Activities.Dispose();
            }
        }
    }
}
