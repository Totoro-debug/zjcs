using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.Cooking;
using Zjcs.Offline.Progression;
using Zjcs.Official.Cooking;
using Zjcs.Official.CookingUI;
using Zjcs.Official.CookingDetailUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;

namespace Zjcs.Offline.CookingUI
{
    public sealed class OfflineCookingDetailContext
    {
        public IProfessionMaterialServices Icons;
        public Func<bool> PlayerAvailable, TradeLimited, TradingInteractionLimited;
        public Func<string, string> Text;
        public Func<string> TradeLimitText;
        public Func<int, int> DisplayRemainTimes;
        public Func<Color> Red;
        public Action<int> PopupEntry;
        public Action<IWindowOperator, int> PopupFullEffect;
        public Action<string> Broadcast;
        public Action PopupAuctionSell;
        public Action<IProfessionItemData, Action> PopupSplit;
        public Action<GameObject> Close;
    }

    // A detail reads the same role and original effect catalog as crafting and
    // character properties. Scene actions remain with their real window owners.
    public sealed class OfflineCookingDetailServices : ICookingDetailServices, IDisposable
    {
        private readonly OfflineCookingPlayerView player;
        private readonly OfflineCookingEffectCatalog effects;
        private readonly OfflineCookingDetailConfiguration configuration;
        private readonly OfflineCookingDetailContext context;
        private readonly Dictionary<int, CookingDetailRecipe> recipes;
        private Dictionary<int, long> observed;
        private bool disposed;
        public OfflineCookingDetailServices(OfflineCookingPlayerView player, OfficialCookingCatalog cooking,
            OfflineCookingEffectCatalog effects, OfflineCookingDetailConfiguration configuration,
            ICookingDescriptionServices descriptions, OfflineCookingDetailContext context)
        {
            this.player = player ?? throw new ArgumentNullException(nameof(player));
            this.effects = effects ?? throw new ArgumentNullException(nameof(effects));
            this.configuration = configuration ?? throw new ArgumentNullException(nameof(configuration));
            Descriptions = descriptions ?? throw new ArgumentNullException(nameof(descriptions));
            this.context = context ?? throw new ArgumentNullException(nameof(context));
            if (cooking == null) throw new ArgumentNullException(nameof(cooking));
            if (context.Icons == null || context.PlayerAvailable == null || context.Text == null || context.DisplayRemainTimes == null
                || context.Red == null || context.PopupEntry == null || context.PopupFullEffect == null || context.TradeLimited == null
                || context.TradingInteractionLimited == null || context.TradeLimitText == null || context.Broadcast == null
                || context.PopupAuctionSell == null || context.PopupSplit == null || context.Close == null)
                throw new ArgumentException("Bind actual cooking detail role, status, formatting and window owners.");
            recipes = cooking.Recipes.ToDictionary(row => row.id, row => new CookingDetailRecipe {
                Id = row.id, Materials = player.Get(row.id).Materials,
                EffectInfos = row.effects.ToDictionary(effect => (CookingEffectType)effect.type, ProjectEffect)
            });
            observed = Snapshot();
        }
        private static CookingDetailEffect ProjectEffect(OfficialCookingEffect effect)
        {
            switch (effect.kind) {
                case "CookingExtraInfoRecovery": return new CookingDetailRecovery { CurePercent = effect.curePercent, CureValue = effect.cureValue };
                case "CookingExtraInfoBuff": return new CookingDetailBuff { StatusEffectId = effect.statusEffectId };
                case "CookingExtraInfoProp": return new CookingDetailProp { PropId = effect.propId, PropTypes = effect.propTypes.Select(value => (ProfessionPropertyType)value).ToList() };
                default: throw new InvalidOperationException("Original cooking effect is unbound: " + effect.kind);
            }
        }
        public ICookingViewPlayer Player => player;
        public bool PlayerAvailable => !disposed && context.PlayerAvailable();
        public event Action<CookingDetailPlayerData> CookingDataUpdated;
        public ICookingViewCatalog Catalog => player;
        public ICookingDescriptionServices Descriptions { get; }
        public IProfessionMaterialServices Icons => context.Icons;
        public IProfessionRuleTipData RuleTips => configuration;
        public CookingDetailRecipe GetRecipe(int id) { Check(); return recipes[id]; }
        public bool TryGetCookingData(int id, out CookingDetailPlayerData data)
        {
            Check();
            var row = player.Profile.Save.Player.CharacterProperties.CookingUses.FirstOrDefault(value => value.CookingId == id);
            data = row == null ? null : new CookingDetailPlayerData { Id = row.CookingId, UseTimes = row.UseTimes };
            return row != null;
        }
        public bool TryGetTierInRange(int id, long count, out CookingEffectTier tier) => effects.TryGetTierInRange(id, count, out tier);
        public bool TryGetTiers(int id, out IReadOnlyList<CookingEffectTier> tiers) => effects.TryGetTiers(id, out tiers);
        public void CalculateCookingPropValue(int id, long count, ref Dictionary<ProfessionPropertyType, long> values)
        {
            Check();
            var result = new Dictionary<int, long>();
            if (!effects.TryAccumulatePermanent(id, count, result)) return;
            foreach (var pair in result) {
                var key = (ProfessionPropertyType)pair.Key;
                if (!values.ContainsKey(key)) values[key] = 0;
                values[key] = unchecked(values[key] + pair.Value);
            }
        }
        public int DisplayRemainTimes(int id) => context.DisplayRemainTimes(id);
        public string VisibleScopesName(int id)
        {
            var recipe = GetRecipe(id);
            if (!recipe.EffectInfos.TryGetValue(CookingEffectType.Buff, out var effect)) return Text(configuration.Item(id).DescriptionKey);
            var status = Descriptions.Status(((CookingDetailBuff)effect).StatusEffectId);
            return string.Join(Text("ui_common_comma"), status.GetVaildShowScopes(Descriptions.ScopeLimited).Select(scope => Text(ScopeNameKey(scope))));
        }
        public void SetFunctionDescription(WorldMultiLanguageText target, int id, string scopes)
            => target.SetKey(configuration.Item(id).FunctionDescriptionKey, scopes);
        public string Text(string key) => context.Text(key);
        public string Format(string key, params object[] args) => string.Format(CultureInfo.CurrentCulture, Text(key), args);
        public object Compact(long value) => CultureNumberArg.Compact(value);
        public string PercentText(float value) => OfficialCookingEffects.GetPercentText(value);
        public string PercentText(int value) => OfficialCookingEffects.GetPercentText(value);
        public string PropertyNameKey(int property) => "PropType." + (ProfessionPropertyType)property;
        public string PropertyValue(int property, long value, Color? color)
            => new ProfessionPropertyLanguage.PropValue((ProfessionPropertyType)property, value, false, false, -1L).ToString(color);
        public string EffectTitleKey(CookingEffectType type) => "ui_cooking_effect_title_" + type;
        public string ScopeNameKey(int scope) => "status_effect_scope_name_" + scope;
        public int CookingBuffCommonEntryId => configuration.CookingBuffCommonEntryId;
        public int ScopeEntryId(int scope) => configuration.ScopeEntryId(scope);
        public Color Red => context.Red();
        public void ValidateEntry(int entry) => configuration.RequireEntry(entry);
        public void PopupEntry(int entry) { Check(); ValidateEntry(entry); context.PopupEntry(entry); }
        public void PopupFullEffect(IWindowOperator owner, int id) { Check(); context.PopupFullEffect(owner, id); }
        public bool CanSplit(int item) => configuration.Item(item).CanSplit;
        public bool IsAuctionable(int item) => configuration.Item(item).IsAuctionable;
        public bool TradeLimited => context.TradeLimited();
        public bool TradingInteractionLimited => context.TradingInteractionLimited();
        public string TradeLimitText => context.TradeLimitText();
        public void Broadcast(string text) => context.Broadcast(text);
        public void PopupAuctionSell() { Check(); context.PopupAuctionSell(); }
        public void PopupSplit(IProfessionItemData item, Action complete) { Check(); context.PopupSplit(item, complete); }
        public void Close(GameObject root) => context.Close(root);
        private Dictionary<int, long> Snapshot() => player.Profile.Save.Player.CharacterProperties.CookingUses.ToDictionary(row => row.CookingId, row => row.UseTimes);
        // The owner invokes this only after a committed role transaction/reload.
        public void SynchronizeCommittedPlayer()
        {
            Check(); var next = Snapshot(); var previous = observed; observed = next;
            foreach (int id in previous.Keys.Union(next.Keys)) {
                if (previous.TryGetValue(id, out var oldValue) && next.TryGetValue(id, out var newValue) && oldValue == newValue) continue;
                TryGetCookingData(id, out var data); CookingDataUpdated?.Invoke(data);
            }
        }
        private void Check() { if (disposed) throw new ObjectDisposedException(nameof(OfflineCookingDetailServices)); }
        public void Dispose() { if (disposed) return; CookingDataUpdated = null; disposed = true; }
    }
}
