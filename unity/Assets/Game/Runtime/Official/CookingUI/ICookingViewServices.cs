using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using ItemType = Zjcs.Official.TreasurePanelData.ItemType;

namespace Zjcs.Official.CookingUI
{
    public interface ICookingViewPlayer : IProfessionItemPlayer
    {
        IReadOnlyCollection<IProfessionItemData> FindItemsByItemType(ItemType type);
    }

    public interface ICookingViewRecipe
    {
        int Id { get; }
        long Count { get; }
        int Type { get; }
        IReadOnlyDictionary<int, long> Materials { get; }
        bool IsLimit(ICookingViewPlayer player);
        long CalcCanMakeCount(ICookingViewPlayer player);
        bool CanMake(ICookingViewPlayer player);
        float RecoveryPercent(ICookingViewPlayer player);
    }

    public interface ICookingViewCatalog
    {
        IReadOnlyDictionary<int, int> Formula2CookingLookup { get; }
        ICookingViewRecipe Get(int id);
        bool TryGet(int id, out ICookingViewRecipe recipe);
        void GetUnlockedCooking(ICookingViewPlayer player, ref List<ICookingViewRecipe> recipes);
        int GetBestUnlockedRecoveryCookingId(ICookingViewPlayer player);
    }

    // Explicit owners of the player, original parsers, pooled icons and windows.
    // The controller retains the original ordering, state and callbacks.
    public interface ICookingViewServices
    {
        ICookingViewPlayer Player { get; }
        bool PlayerAvailable { get; }
        bool AwardManagerAvailable { get; }
        ICookingViewCatalog Catalog { get; }
        IProfessionMaterialServices Icons { get; }
        ICookingNewMarkManager NewMarks { get; }
        long MaxCookingCountAtATime { get; }
        long CookingRecoveryCountThreshold { get; }
        int PlayerExpItemId { get; }
        IProfessionItemInfo GetItem(int id);
        ItemType GetItemType(IProfessionItemInfo info);
        int GetRank(IProfessionItemInfo info);
        ICookingViewRecipe GetRecipePart(IProfessionItemInfo info);
        int CompareFormulaItems(IProfessionItemData left, IProfessionItemData right);
        object Compact(long count);
        bool CanGet(int itemId, ICookingViewPlayer player);
        void SetDescription(WorldMultiLanguageText text, int recipeId);
        void PopupFormula(IProfessionItemInfo info, IWindowOperator owner, long required, Action<GameObject> initialized);
        void ShowFormulaUse(GameObject root, bool show);
        void RegisterRewardHandler(Func<object, bool> handler);
        void RemoveRewardHandler(Func<object, bool> handler);
        bool IsCookingReward(object message);
        void ShowAward(object message, string titleKey);
        void Cook(int recipeId, long count, Action complete);
        void Broadcast(string key, params object[] arguments);
    }
}
