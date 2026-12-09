using System;
using System.Collections.Generic;
using System.Linq;
using Zjcs.Offline.Cooking;
using Zjcs.Offline.Progression;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Official.Cooking;
using Zjcs.Official.CookingUI;
using Zjcs.Official.ProfessionUI;
using ItemType = Zjcs.Official.TreasurePanelData.ItemType;

namespace Zjcs.Offline.CookingUI
{
    // The role owns this view across page opens. The original new marks are
    // transient role state; recipe learning remains in the existing save.
    public sealed class OfflineCookingPlayerView : ICookingViewPlayer, ICookingViewCatalog, IDisposable
    {
        private readonly OfflineMainlineProgressSession profile;
        private readonly OfficialCookingCatalog cooking;
        private readonly OfflineCookingAssets assets;
        private readonly OfflineNativeInventoryView inventory;
        private readonly Func<double> maxHp;
        private readonly Dictionary<int, ICookingViewRecipe> recipes;
        private readonly Dictionary<int, int> formulas;
        private readonly NewMarkManager newMarks;
        public OfflineCookingService Operations { get; }
        internal OfflineMainlineProgressSession Profile => profile;
        public ICookingNewMarkManager NewMarks => newMarks;
        public IReadOnlyDictionary<int, int> Formula2CookingLookup => formulas;
        public event Action<IProfessionItemData, long, object> OnItemCountUpdate {
            add => inventory.OnItemCountUpdate += value;
            remove => inventory.OnItemCountUpdate -= value;
        }
        public OfflineCookingPlayerView(OfflineMainlineProgressSession profile, OfficialCookingCatalog cooking,
            OfflineCookingAssets assets, Func<double> maxHp, Func<int, bool> canExpire,
            Func<object, bool> canGetFromMap, Action newMarkChanged)
        {
            this.profile = profile ?? throw new ArgumentNullException(nameof(profile));
            this.cooking = cooking ?? throw new ArgumentNullException(nameof(cooking));
            this.assets = assets ? assets : throw new ArgumentNullException(nameof(assets));
            this.maxHp = maxHp ?? throw new ArgumentNullException(nameof(maxHp));
            Operations = new OfflineCookingService(profile, cooking);
            recipes = cooking.Recipes.ToDictionary(row => row.id, row => (ICookingViewRecipe)new Recipe(this, row));
            formulas = cooking.Recipes.Where(row => row.formulaItemId > 0).ToDictionary(row => row.formulaItemId, row => row.id);
            inventory = new OfflineNativeInventoryView(profile, id => assets.Item(id),
                () => assets.Data.Items.Select(item => item.ClassId), canExpire, canGetFromMap);
            newMarks = new NewMarkManager(this, newMarkChanged ?? throw new ArgumentNullException(nameof(newMarkChanged)));
        }
        public long GetItemAmount(int id) => inventory.GetItemAmount(id);
        public IProfessionItemData GetItemData(int id) => inventory.GetItemData(id);
        public bool CanGetItemFromMapLocation(object location) => inventory.CanGetItemFromMapLocation(location);
        public IReadOnlyCollection<IProfessionItemData> FindItemsByItemType(ItemType type)
            => profile.Save.Player.Inventory.Where(row => row != null && cooking.TryGetItem(row.ItemId, out var item)
                && item.itemType == (int)type).Select(row => GetItemData(row.ItemId)).ToArray();
        public ICookingViewRecipe Get(int id) => recipes[id];
        public bool TryGet(int id, out ICookingViewRecipe recipe) => recipes.TryGetValue(id, out recipe);
        public void GetUnlockedCooking(ICookingViewPlayer player, ref List<ICookingViewRecipe> values)
        {
            RequirePlayer(player);
            OfficialCookingQueries.GetUnlockedCooking(cooking.Recipes.Select(row => Get(row.id)), recipe => recipe.IsLimit(player), ref values);
        }
        public int GetBestUnlockedRecoveryCookingId(ICookingViewPlayer player)
        {
            RequirePlayer(player);
            var rows = cooking.Recipes.Where(row => row.type == 0).Select(row => Get(row.id)).ToArray();
            return OfficialCookingQueries.GetBestUnlockedRecoveryCookingId(rows.Length == 0 ? null : rows,
                recipe => recipe.IsLimit(player), recipe => recipe.RecoveryPercent(player), recipe => recipe.Id,
                UnityEngine.Debug.LogError);
        }
        private void RequirePlayer(ICookingViewPlayer player)
        { if (!ReferenceEquals(player, this)) throw new ArgumentException("Use the owning cooking role."); }
        public void Synchronize() => inventory.Synchronize();
        public void PublishCounts(IEnumerable<int> ids, object source) => inventory.PublishCounts(ids, source);
        public CookingResult LearnFormula(int id)
        {
            Synchronize();
            var result = Operations.LearnFormula(id);
            if (result.IsApplied) PublishCounts(new[] { id }, new FormulaUse());
            return result;
        }
        public void Dispose() { newMarks.Dispose(); inventory.Dispose(); }

        private sealed class Recipe : ICookingViewRecipe
        {
            private readonly OfflineCookingPlayerView owner;
            private readonly OfficialCookingRecipe row;
            public int Id => row.id;
            public long Count => row.count;
            public int Type => row.type;
            public IReadOnlyDictionary<int, long> Materials { get; }
            public Recipe(OfflineCookingPlayerView owner, OfficialCookingRecipe row)
            {
                this.owner = owner; this.row = row;
                Materials = row.materials?.ToDictionary(material => material.itemId, material => material.count);
            }
            public bool IsLimit(ICookingViewPlayer player)
            { if (player == null) return true; owner.RequirePlayer(player); return !owner.Operations.IsUnlocked(row); }
            public long CalcCanMakeCount(ICookingViewPlayer player)
            {
                owner.RequirePlayer(player);
                return OfficialCookingQueries.CalcCanMakeCount(Materials, owner.cooking.Data.maxCookingCountAtATime, player.GetItemAmount);
            }
            public bool CanMake(ICookingViewPlayer player) => row.conditionType != "AlwaysCondition" && CalcCanMakeCount(player) > 0;
            public float RecoveryPercent(ICookingViewPlayer player)
            {
                owner.RequirePlayer(player);
                var effect = row.effects.First(value => value.type == 0 && value.kind == "CookingExtraInfoRecovery");
                return OfficialCookingQueries.GetTotalCurePercent(effect.curePercent, effect.cureValue, owner.maxHp());
            }
        }
        private sealed class FormulaUse { }
        private sealed class NewMarkManager : ICookingNewMarkManager, IDisposable
        {
            private readonly OfflineCookingPlayerView owner;
            private readonly Action changed;
            private readonly HashSet<int> unlocked = new HashSet<int>();
            public NewMarkManager(OfflineCookingPlayerView owner, Action changed)
            { this.owner = owner; this.changed = changed; unlocked.Clear(); owner.OnItemCountUpdate += CountUpdated; }
            private void CountUpdated(IProfessionItemData data, long before, object source)
            {
                if (owner.assets.Item(data.Id).ItemType == (int)ItemType.CookingFormula && data.Count < before
                    && source is FormulaUse && owner.formulas.TryGetValue(data.Id, out int value) && unlocked.Add(value)) changed();
            }
            public void RemoveNewMark(int id) { if (unlocked.Remove(id)) changed(); }
            public bool IsNew(int id) => unlocked.Contains(id);
            public void Dispose() => owner.OnItemCountUpdate -= CountUpdated;
        }
    }
}
