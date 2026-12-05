using System.Collections.Generic;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.ItemAppearanceUI
{
    // Projections of the original item/append-appearance/time-limit records.
    // The actual item catalog supplies these values, rather than the icon.
    public interface IAppendAppearanceItemInfo : IProfessionItemInfo
    {
        object PartInfo { get; }
        bool IsTimeLimit { get; }
        ItemTimeLimitInfo ItemTimeLimitInfo { get; }
    }
    public sealed class ItemTimeLimitInfo
    {
        public int Duration;
    }
    public sealed class AppendAppearanceInfo
    {
        public int ClassId;
        public Dictionary<Sex, int> SkinDict;
        public Dictionary<Sex, string> IconDict;
        public bool IsUseSpine;
        public IAppendAppearanceItemInfo ItemInfo;
    }
}
