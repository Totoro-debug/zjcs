using UnityEngine;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.PropertyTooltipUI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeHudView
    {
        private OfflinePropertyTooltipWindows propertyTooltips;
        private OfflinePropertyTooltipWindows PropertyTooltips => propertyTooltips ??
            (propertyTooltips = new OfflinePropertyTooltipWindows(nativeCurrencyWindows, host.HomeLocalization,
                OfflineHomeHudAssets.LoadDefault().defaultFont, rank => nativePlayerServices.GetSeasonNameByRank(rank)));

        internal void PopupPropertyEntry(IWindowOperator owner, string icon, ProfessionItemText name,
            ProfessionItemText description, bool controlXPos)
            => PropertyTooltips.PopupEntry(owner, icon, name, description, controlXPos);
        internal void PopupPropertyBlessing(IWindowOperator owner, int rank, string description,
            bool effect, string noEffect, string noSeason)
            => PropertyTooltips.PopupBlessing(owner, rank, description, effect, noEffect, noSeason);
    }
}
