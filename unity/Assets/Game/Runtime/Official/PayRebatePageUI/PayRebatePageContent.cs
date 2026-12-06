using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.PayRebate;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using PlayerAnimationAppearance=Zjcs.Official.CombatAppearance.PlayerAnimationAppearance;
using TextKeyArgWrap=Zjcs.Official.ItemFilterListUI.ItemFilterListLanguage.TextKeyArgWrap;
namespace Zjcs.Official.PayRebatePageUI
{
    // Common unchanged band ordering, rule arguments and independent reward preview.
    public static class PayRebatePageContent
    {
        public static void FillBands(IReadOnlyList<TopUpRebateSetting> settings,ECurrencyType currency,List<TopUpRebateItem> items)
        {
            int count = settings.Count, lastMinimum = 0;
            for (int index = 0; index < count; index++) {
                var setting = settings[index];
                TextKeyArgWrap range;
                if (index == count - 1) {
                    lastMinimum = setting.MinStarValue[currency];
                    range = new TextKeyArgWrap("pay_top_up_rebate_level_2", lastMinimum);
                }
                else {
                    int minimum = setting.MinStarValue[currency];
                    if (minimum != 0) minimum++;
                    int maximum = settings[index + 1].MinStarValue[currency];
                    range = new TextKeyArgWrap("pay_top_up_rebate_level_1", minimum, maximum);
                }
                var description = new TextKeyArgWrap("pay_top_up_rebate_rule_voucher", setting.VoucherPercent);
                items[index].SetContent(range, description);
            }
            items[count].SetContent(
                new TextKeyArgWrap("pay_top_up_rebate_level_3_extra_rank", lastMinimum),
                new TextKeyArgWrap("pay_top_up_rebate_level_3_extra_award"));
        }
        public static void RefreshPreview(PlayerAnimationAppearance appearance,IPayRebatePageServices services)
        {
            var playerAppearance=services.AppearanceData;
            var preview = new AppearanceData {
                SkinMap = new Dictionary<SkinType, SkinData>(playerAppearance.SkinMap),
                DyeMap = new Dictionary<DyeType, SkinDyeData>(playerAppearance.DyeMap),
                AppendAppearanceDict = new Dictionary<SkinType, int>(playerAppearance.AppendAppearanceDict),
                EquipSkinDict = new Dictionary<EquipPos, int>(playerAppearance.EquipSkinDict),
                ModifyTimeStamp = playerAppearance.ModifyTimeStamp
            };
            preview.SkinMap.Remove(SkinType.sWeapon);
            preview.AppendAppearanceDict.Remove(SkinType.sWeapon);
            preview.EquipSkinDict.Remove(EquipPos.SecondWeapon);
            int itemId = services.AppearanceItemId(services.Sex);
            if (!services.HasAppearance(itemId)) {
                Debug.LogError("[Top Up Rebate] can`t find AppendAppearanceInfo by item id:" + itemId);
                return;
            }
            preview.AppendAppearanceDict[SkinType.body] = itemId;
            appearance.RefreshAppearance(services.PlayerId, services.Sex, services.Profession, preview);
        }
        public static void FormatRule(WorldMultiLanguageText text,IPayRebatePageServices services)
        {
            // Nested arguments must use the owning popup's original text catalog,
            // just as the outer rule does, rather than another scene's language.
            string key = "UI_" + services.Currency + "_Count";
            var localize = text.Localizer ?? WorldMultiLanguageText.Localize;
            var currency = new CultureTextArg(string.Format(localize(key), 1), null, false);
            var ratio = CultureNumberArg.Compact(services.CurrencyStarRatio);
            text.Format(currency, ratio);
        }
    }
}
