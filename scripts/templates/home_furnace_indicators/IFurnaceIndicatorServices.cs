using System;
using System.Collections.Generic;
using UnityEngine.Events;
using Zjcs.Official.CookingUI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.HomeFurnaceIndicators
{
    public interface IFurnaceGemTipScope
    {
        UnityEvent OnCanMergeStateChanged { get; }
        bool CanMergeState { get; }
    }
    public interface IFurnaceTipNodeServices : IFurnaceIndicatorServices
    {
        IFurnaceGemTipScope GemScope { get; }
    }
    public interface IFurnaceIndicatorServices
    {
        ICookingViewPlayer Player { get; }
        ICookingViewCatalog Catalog { get; }
        ICookingNewMarkManager NewMarks { get; }
        long CookingRecoveryCountThreshold { get; }
        int ItemType(IProfessionItemInfo info);
        bool HasFurnace { get; }
        void GetUnlockedCookingByEffectType(int type, ICookingViewPlayer player, ref List<ICookingViewRecipe> recipes);
        IDisposable SubscribeNewMarks(Action changed);
        bool GemManagerAvailable { get; }
        UnityEvent OnCanMergeStateChanged { get; }
        bool CanMergeState { get; }
        bool GemMergeLimited { get; }
        bool InlayLimited { get; }
        void ShowWeaponInlay(bool withoutTabGroup, bool hideRedDot);
    }
}
