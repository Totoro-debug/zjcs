using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.Cooking;
using Zjcs.Official.CookingUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;

namespace Zjcs.Official.CookingDetailUI
{
    public enum CookingEffectType { Recovery, Buff, Prop }
    public abstract class CookingDetailEffect { }
    public sealed class CookingDetailRecovery : CookingDetailEffect { public float CurePercent; public double CureValue; }
    public sealed class CookingDetailBuff : CookingDetailEffect { public int StatusEffectId; }
    public sealed class CookingDetailProp : CookingDetailEffect { public int PropId; public List<ProfessionPropertyType> PropTypes; }
    public sealed class CookingDetailPlayerData { public int Id; public long UseTimes; }
    public sealed class CookingDetailRecipe
    {
        public int Id;
        public IReadOnlyDictionary<CookingEffectType, CookingDetailEffect> EffectInfos;
        public IReadOnlyDictionary<int, long> Materials;
    }
    public interface ICookingDetailServices
    {
        ICookingViewPlayer Player { get; }
        bool PlayerAvailable { get; }
        event Action<CookingDetailPlayerData> CookingDataUpdated;
        ICookingViewCatalog Catalog { get; }
        ICookingDescriptionServices Descriptions { get; }
        IProfessionMaterialServices Icons { get; }
        IProfessionRuleTipData RuleTips { get; }
        CookingDetailRecipe GetRecipe(int id);
        bool TryGetCookingData(int id, out CookingDetailPlayerData data);
        bool TryGetTierInRange(int id, long count, out CookingEffectTier tier);
        bool TryGetTiers(int id, out IReadOnlyList<CookingEffectTier> tiers);
        void CalculateCookingPropValue(int id, long count, ref Dictionary<ProfessionPropertyType, long> values);
        int DisplayRemainTimes(int statusId);
        string VisibleScopesName(int id);
        void SetFunctionDescription(WorldMultiLanguageText target, int id, string scopes);
        string Text(string key);
        string Format(string key, params object[] args);
        object Compact(long value);
        string PercentText(float value);
        string PercentText(int value);
        string PropertyNameKey(int property);
        string PropertyValue(int property, long value, Color? color);
        string EffectTitleKey(CookingEffectType type);
        string ScopeNameKey(int scope);
        int CookingBuffCommonEntryId { get; }
        int ScopeEntryId(int scope);
        Color Red { get; }
        void ValidateEntry(int entry);
        void PopupEntry(int entry);
        void PopupFullEffect(IWindowOperator owner, int cookingId);
        bool CanSplit(int item);
        bool IsAuctionable(int item);
        bool TradeLimited { get; }
        bool TradingInteractionLimited { get; }
        string TradeLimitText { get; }
        void Broadcast(string text);
        void PopupAuctionSell();
        void PopupSplit(IProfessionItemData item, Action complete);
        void Close(GameObject root);
    }
}
