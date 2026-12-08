using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.Cooking;
using Zjcs.Official.CookingUI;
using Zjcs.Official.ItemMergeUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using ItemType = Zjcs.Official.TreasurePanelData.ItemType;
using SourceOperate = Zjcs.Official.TreasureTaskRules.SourceOperate;

namespace Zjcs.Offline.CookingUI
{
    public sealed class OfflineCookingReward
    {
        public readonly int ItemId;
        public readonly long Amount;
        public SourceOperate Source => SourceOperate.Cooking;
        internal OfflineCookingReward(int id, long amount) { ItemId = id; Amount = amount; }
    }
    public sealed class OfflineCookingViewContext
    {
        public IProfessionMaterialServices Icons;
        public ProfessionAwardManager<object> Awards;
        public Action<OfflineCookingReward, string> ShowAward;
        public Action<Action> DispatchResponse;
        public Action<CookingResult> Failed;
        public Action<WorldMultiLanguageText, int> SetDescription;
        public Action<IProfessionItemInfo, IWindowOperator, long, Action<GameObject>> PopupFormula;
        public Action<GameObject, bool> ShowFormulaUse;
        public Func<int, ICookingViewPlayer, bool> CanGet;
        public Func<long, object> Compact;
        public Action<string, object[]> Broadcast;
    }
    public sealed class OfflineCookingViewServices : ICookingViewServices, IDisposable
    {
        private readonly OfflineCookingPlayerView player;
        private readonly OfficialCookingCatalog cooking;
        private readonly OfflineCookingAssets assets;
        private readonly OfflineCookingViewContext context;
        private readonly List<Func<object, bool>> handlers = new List<Func<object, bool>>();
        private bool disposed;
        public ICookingViewPlayer Player => player;
        public bool PlayerAvailable => !disposed;
        public bool AwardManagerAvailable => true;
        public ICookingViewCatalog Catalog => player;
        public IProfessionMaterialServices Icons => context.Icons;
        public ICookingNewMarkManager NewMarks => player.NewMarks;
        public long MaxCookingCountAtATime => cooking.Data.maxCookingCountAtATime;
        public long CookingRecoveryCountThreshold => cooking.Data.cookingRecoveryCountThreshold;
        public int PlayerExpItemId => assets.Data.PlayerExpItemId;
        public OfflineCookingViewServices(OfflineCookingPlayerView player, OfficialCookingCatalog cooking,
            OfflineCookingAssets assets, OfflineCookingViewContext context)
        {
            this.player = player ?? throw new ArgumentNullException(nameof(player));
            this.cooking = cooking ?? throw new ArgumentNullException(nameof(cooking));
            this.assets = assets ? assets : throw new ArgumentNullException(nameof(assets));
            this.context = context ?? throw new ArgumentNullException(nameof(context));
            if (context.Icons == null || context.Awards == null || context.ShowAward == null || context.DispatchResponse == null
                || context.Failed == null || context.SetDescription == null || context.PopupFormula == null
                || context.ShowFormulaUse == null || context.CanGet == null || context.Compact == null || context.Broadcast == null)
                throw new ArgumentException("Bind the actual cooking inventory, windows and completion callbacks.");
        }
        public IProfessionItemInfo GetItem(int id) => assets.Item(id);
        public ItemType GetItemType(IProfessionItemInfo info) => (ItemType)assets.Item(info.ClassId).ItemType;
        public int GetRank(IProfessionItemInfo info) => assets.Item(info.ClassId).Rank;
        public ICookingViewRecipe GetRecipePart(IProfessionItemInfo info) => player.TryGet(info.ClassId, out var recipe) ? recipe : null;
        // CookingPanel calls the original default record comparer. Its default
        // priority is type, quality, ID descending, including formula records.
        public int CompareFormulaItems(IProfessionItemData left, IProfessionItemData right)
        {
            int result = ItemMergeViewComparer.ComparerResult((long)GetItemType(left.Info), (long)GetItemType(right.Info), ComparerOrderType.Desc);
            if (result == 0) result = ItemMergeViewComparer.ComparerResult((long)left.GetQuality(), (long)right.GetQuality(), ComparerOrderType.Desc);
            return result == 0 ? ItemMergeViewComparer.ComparerResult(left.Id, right.Id, ComparerOrderType.Desc) : result;
        }
        public object Compact(long count) => context.Compact(count);
        public bool CanGet(int id, ICookingViewPlayer owner)
        { if (!ReferenceEquals(owner, player)) throw new ArgumentException("Use the owning cooking role."); return context.CanGet(id, owner); }
        public void SetDescription(WorldMultiLanguageText text, int id) => context.SetDescription(text, id);
        public void PopupFormula(IProfessionItemInfo info, IWindowOperator owner, long required, Action<GameObject> initialized)
            => context.PopupFormula(info, owner, required, initialized);
        public void ShowFormulaUse(GameObject root, bool show) => context.ShowFormulaUse(root, show);
        public void RegisterRewardHandler(Func<object, bool> handler) { EnsureAlive(); handlers.Add(handler); context.Awards.RegisterHandler(handler); }
        public void RemoveRewardHandler(Func<object, bool> handler) { handlers.Remove(handler); context.Awards.RemoveHandler(handler); }
        public bool IsCookingReward(object message) => message is OfflineCookingReward reward && reward.Source == SourceOperate.Cooking;
        public void ShowAward(object message, string titleKey)
        {
            if (!(message is OfflineCookingReward reward)) throw new ArgumentException("Use the committed cooking reward packet.");
            context.ShowAward(reward, titleKey);
        }
        public void Broadcast(string key, params object[] arguments) => context.Broadcast(key, arguments);
        public void Cook(int id, long amount, Action complete)
        {
            EnsureAlive(); player.Synchronize();
            var result = player.Operations.Craft(id, amount);
            if (result.IsApplied) {
                var reward = new OfflineCookingReward(id, result.Count);
                player.PublishCounts(player.Get(id).Materials.Keys.Concat(new[] { id }), reward);
                context.Awards.ShowAward(reward);
            }
            else context.Failed(result);
            context.DispatchResponse(() => { if (!disposed) complete?.Invoke(); });
        }
        private void EnsureAlive() { if (disposed) throw new ObjectDisposedException(nameof(OfflineCookingViewServices)); }
        public void Dispose()
        {
            if (disposed) return;
            foreach (var handler in handlers) context.Awards.RemoveHandler(handler);
            handlers.Clear(); disposed = true;
        }
    }
}
