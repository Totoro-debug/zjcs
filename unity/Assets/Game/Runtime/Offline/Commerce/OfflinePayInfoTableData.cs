using System;
using System.Collections.Generic;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.Commerce
{
    // Selected original MoneyCostInfoParser/RuleTipInfoParser projections.
    // This view has no player, ledger or persistence dependency.
    public sealed class OfflinePayInfoTableData : IProfessionRuleTipData
    {
        readonly JObject data;
        public int RowCount => ((JArray)data["rows"]).Count;
        public OfflinePayInfoTableData()
        {
            var asset=Resources.Load<TextAsset>("HomeAirship/Rebate/pay-info-table-data");
            if(!asset)throw new InvalidOperationException("Original payment table configuration is unavailable.");
            data=JObject.Parse(asset.text);
            if(string.IsNullOrEmpty((string)data["manifest"])||!(data["rows"] is JArray rows)||rows.Count==0)
                throw new FormatException("Use the fixed original payment table configuration.");
        }
        public string GetTitleKey(string key) => (string)(data["rules"]?[key]?["title"]
            ?? throw new ArgumentException("Original payment rule is unavailable: "+key));
        public IReadOnlyList<string> GetTipsKey(string key)
        {
            var result=new List<string>();
            foreach(var value in (JArray)(data["rules"]?[key]?["tips"]
                ?? throw new ArgumentException("Original payment tips are unavailable: "+key))) result.Add((string)value);
            return result.AsReadOnly();
        }
        public IEnumerable<IEnumerable<ProfessionRuleTextKeyArg>> Rows(bool voucher)
        {
            foreach(var row in (JArray)data["rows"])
            {
                var price=new ProfessionRuleTextKeyArg("UI_Cost_CNY",(float)row["price"]);
                var value=voucher?new ProfessionRuleTextKeyArg("{0}",(long)row["voucher"])
                    :new ProfessionRuleTextKeyArg("{0}",(float)row["star"]);
                yield return voucher?new[]{value,price}:new[]{price,value};
            }
        }
    }
}
