using System;
using UnityEngine;
using Zjcs.Official.HomeCurrencyWindowsUI;

namespace Zjcs.Offline.HomeCurrencyUI
{
    public static class OfflineHomeQuickBuyGroupCatalog
    {
        [Serializable] sealed class Data { public int region;public HomeQuickBuyLimitGroupInfo[] groups; }
        public static HomeQuickBuyLimitRules LoadDefault()
        {
            var asset=Resources.Load<TextAsset>("QuickBuy/quick-buy-groups");
            if(!asset)throw new InvalidOperationException("Current original quick-buy groups are unbound.");
            var data=JsonUtility.FromJson<Data>(asset.text);
            if(data.groups==null)throw new InvalidOperationException("Current quick-buy group fields are absent.");
            return new HomeQuickBuyLimitRules(data.groups,data.region);
        }
    }
}
