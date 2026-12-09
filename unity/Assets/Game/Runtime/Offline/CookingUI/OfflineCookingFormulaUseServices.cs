using System;
using UnityEngine;
using Zjcs.Offline.Cooking;
using Zjcs.Official.ItemDetailUI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.CookingUI
{
    public sealed class OfflineCookingFormulaUseContext
    {
        public ProfessionAwardManager<object> Awards;
        public Action<Action> DispatchResponse;
        public Action<CookingResult> Failed;
        public Action<string, object[]> Broadcast;
        public Func<int, object> ItemName;
        public Action<int> ItemNotEnough;
        public Action<GameObject> CloseParent;
        public Action<IItemUseAward, IWindowOperator> MergeAndShowAward;
    }

    // Original ItemUseEffectCookingFormula uses the same durable role and
    // inventory notifications as CookingPanel. A detail never creates a second
    // role, grants an award or writes a separate learned-recipe cache.
    public sealed class OfflineCookingFormulaUseServices : IItemUseContentServices
    {
        private readonly OfflineCookingPlayerView player;
        private readonly OfficialCookingCatalog cooking;
        private readonly OfflineCookingAssets assets;
        private readonly OfflineCookingFormulaUseContext context;
        public OfflineCookingFormulaUseServices(OfflineCookingPlayerView player, OfficialCookingCatalog cooking,
            OfflineCookingAssets assets, OfflineCookingFormulaUseContext context)
        {
            this.player = player ?? throw new ArgumentNullException(nameof(player));
            this.cooking = cooking ?? throw new ArgumentNullException(nameof(cooking));
            this.assets = assets ? assets : throw new ArgumentNullException(nameof(assets));
            this.context = context ?? throw new ArgumentNullException(nameof(context));
            if (context.Awards == null || context.DispatchResponse == null || context.Failed == null
                || context.Broadcast == null || context.ItemName == null || context.ItemNotEnough == null
                || context.CloseParent == null || context.MergeAndShowAward == null)
                throw new ArgumentException("Bind actual formula feedback, window lifecycle and award owners.");
        }
        public IProfessionItemPlayer Player => player;
        public long ItemBatchUseMinCount => cooking.Data.minBatchUseCount;
        public long ItemBatchUseMaxCount => cooking.Data.maxBatchUseCount;
        public bool CanUseInBatches(int id) => Formula(id).canUseInBatches;
        public bool CanOverlap(int id) { Formula(id); return assets.Item(id).CanOverlap; }
        // ItemUseEffectCookingFormula inherits both original defaults.
        public bool IsCanUse(int id, long count) { Formula(id); return true; }
        public string UseButtonText(int id) { Formula(id); return null; }
        public void UseItem(int id, long count, IWindowOperator owner, Action<long> success)
        {
            var item = Formula(id);
            if (count <= 0 || !item.canUse || !item.canUseInBatches && count != 1) {
                context.Failed(new CookingResult { Status = CookingResultStatus.InvalidAmount, ItemId = id });
                return;
            }
            var result = player.LearnFormula(id);
            if (!result.IsApplied) { context.Failed(result); return; }
            context.DispatchResponse(() => {
                success?.Invoke(count);
                context.Broadcast("ui_cooking_use_formula", new[] { context.ItemName(result.ItemId) });
            });
        }
        public void ItemNotEnough(int id) => context.ItemNotEnough(id);
        public void CloseParent(GameObject window) => context.CloseParent(window);
        public IDisposable RegisterAwardHandler(Func<IItemUseAward, bool> handler)
        {
            if (handler == null) throw new ArgumentNullException(nameof(handler));
            Func<object, bool> actual = message => message is IItemUseAward award && handler(award);
            context.Awards.RegisterHandler(actual);
            return new Registration(context.Awards, actual);
        }
        public void MergeAndShowAward(IItemUseAward award, IWindowOperator owner) => context.MergeAndShowAward(award, owner);
        private OfficialCookingItem Formula(int id)
        {
            if (!cooking.TryGetItem(id, out var item) || item.itemType != OfflineCookingService.CookingFormulaItemType
                || !cooking.TryGetFormulaRecipe(id, out _))
                throw new ArgumentException("Use an original cooking formula item: " + id);
            return item;
        }
        private sealed class Registration : IDisposable
        {
            private ProfessionAwardManager<object> awards;
            private readonly Func<object, bool> handler;
            public Registration(ProfessionAwardManager<object> awards, Func<object, bool> handler)
            { this.awards = awards; this.handler = handler; }
            public void Dispose() { awards?.RemoveHandler(handler); awards = null; }
        }
    }
}
