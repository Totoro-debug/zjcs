using System;
using System.Collections.Generic;
using System.IO;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Official.PayRebate;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.Commerce
{
    /// <summary>Loads the selected native rebate bands and exposes cumulative entitlement.</summary>
    public sealed class OfflineCashRebateRules
    {
        readonly IReadOnlyList<TopUpRebateSetting> bands;
        readonly IReadOnlyDictionary<int,int> appearances;
        public int VoucherItemId { get; }
        public string Manifest { get; }
        public IReadOnlyList<TopUpRebateSetting> Bands => bands;
        public int AppearanceItemId(Sex sex)
        {
            int key = (int)sex;
            foreach (var row in appearances)
                if (row.Key == key) return row.Value;
            throw new InvalidOperationException("The selected native rebate appearance is unavailable: " + sex);
        }
        public bool HasAppearance(int itemId)
        {
            foreach (var row in appearances) if (row.Value == itemId) return true;
            return false;
        }

        OfflineCashRebateRules(string manifest, IReadOnlyList<TopUpRebateSetting> bands,
            int voucherItemId, IReadOnlyDictionary<int,int> appearances)
        { Manifest = manifest; this.bands = bands; VoucherItemId = voucherItemId; this.appearances = appearances; }

        public int CurrentVoucher(long cashRechargeValue)
        {
            if (cashRechargeValue < 0) throw new ArgumentOutOfRangeException(nameof(cashRechargeValue));
            return TopUpRebateCalculator.GetCurrentVoucher(cashRechargeValue, ECurrencyType.CNY, bands);
        }
        public string CurrentFormula(long cashRechargeValue)
        {
            if (cashRechargeValue < 0) throw new ArgumentOutOfRangeException(nameof(cashRechargeValue));
            return TopUpRebateCalculator.GetCurrentVoucherFormulaString(cashRechargeValue, ECurrencyType.CNY, bands);
        }
        public IReadOnlyDictionary<int,long> CurrentAwards(long cashRechargeValue)
        {
            if (cashRechargeValue < 0) throw new ArgumentOutOfRangeException(nameof(cashRechargeValue));
            return TopUpRebateCalculator.TryGetPayRebateAward(cashRechargeValue, ECurrencyType.CNY,
                bands, VoucherItemId, appearances, out var awards) ? awards
                : new Dictionary<int,long> { [VoucherItemId] = 0 };
        }
        public static OfflineCashRebateRules LoadDefault()
        {
            TextAsset asset = Resources.Load<TextAsset>("Commerce/pay-rebate-rules-current");
            if (!asset) throw new InvalidDataException("The selected native rebate rules are missing.");
            var root = JObject.Parse(asset.text);
            string manifest = (string)root["manifest"];
            if (string.IsNullOrEmpty(manifest) || !(root["bands"] is JArray rows) || rows.Count == 0)
                throw new FormatException("The selected native rebate rules are invalid.");
            var result = new List<TopUpRebateSetting>(rows.Count);
            foreach (JObject row in rows)
            {
                var minimums = new Dictionary<ECurrencyType,int>();
                foreach (JProperty value in ((JObject)row["MinStarValue"]).Properties())
                    minimums[(ECurrencyType)int.Parse(value.Name, System.Globalization.CultureInfo.InvariantCulture)] = (int)value.Value;
                result.Add(new TopUpRebateSetting(minimums, (int)row["VoucherPercent"]));
            }
            if (!(root["appearance_items"] is JObject appearanceRows) || appearanceRows.Count == 0
                || (int?)root["voucher_item_id"] <= 0 || root["voucher_item_id"] == null)
                throw new FormatException("The selected native rebate award configuration is invalid.");
            var appearances = new Dictionary<int,int>();
            var itemIds = new HashSet<int>();
            foreach (JProperty value in appearanceRows.Properties())
            {
                int itemId = (int)value.Value;
                if (itemId <= 0 || itemId == (int)root["voucher_item_id"] || !itemIds.Add(itemId))
                    throw new FormatException("The selected native rebate appearance identities are invalid.");
                appearances.Add(int.Parse(value.Name, System.Globalization.CultureInfo.InvariantCulture), itemId);
            }
            return new OfflineCashRebateRules(manifest, result, (int)root["voucher_item_id"], appearances);
        }
    }
}
