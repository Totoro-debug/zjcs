using System;
using System.Collections.Generic;
using System.IO;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Official.PayRebate;

namespace Zjcs.Offline.Commerce
{
    /// <summary>Loads the selected native rebate bands and exposes cumulative entitlement.</summary>
    public sealed class OfflineCashRebateRules
    {
        readonly IReadOnlyList<TopUpRebateSetting> bands;
        public string Manifest { get; }
        public IReadOnlyList<TopUpRebateSetting> Bands => bands;

        OfflineCashRebateRules(string manifest, IReadOnlyList<TopUpRebateSetting> bands)
        { Manifest = manifest; this.bands = bands; }

        public int CurrentVoucher(long cashRechargeValue)
        {
            if (cashRechargeValue < 0) throw new ArgumentOutOfRangeException(nameof(cashRechargeValue));
            return TopUpRebateCalculator.GetCurrentVoucher(cashRechargeValue, ECurrencyType.CNY, bands);
        }
        public static OfflineCashRebateRules LoadDefault()
        {
            TextAsset asset = Resources.Load<TextAsset>("Commerce/pay-rebate-rules-current");
            if (!asset) throw new InvalidDataException("The selected native rebate rules are missing.");
            var root = JObject.Parse(asset.text);
            string manifest = (string)root["manifest"];
            if (manifest != "911_156995" || !(root["bands"] is JArray rows) || rows.Count == 0)
                throw new FormatException("The selected native rebate rules are invalid.");
            var result = new List<TopUpRebateSetting>(rows.Count);
            foreach (JObject row in rows)
            {
                var minimums = new Dictionary<ECurrencyType,int>();
                foreach (JProperty value in ((JObject)row["MinStarValue"]).Properties())
                    minimums[(ECurrencyType)int.Parse(value.Name, System.Globalization.CultureInfo.InvariantCulture)] = (int)value.Value;
                result.Add(new TopUpRebateSetting(minimums, (int)row["VoucherPercent"]));
            }
            return new OfflineCashRebateRules(manifest, result);
        }
    }
}
