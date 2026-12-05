using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeAwardUI;

namespace Zjcs.Official.HomeCartWindowsUI
{
    public sealed class HomeCartAwardPanelServices:IHomeAwardPanelServices
    {
        readonly IHomeCartWindowServices cart;
        public HomeCartAwardPanelServices(IHomeCartWindowServices cart)
        {this.cart=cart??throw new ArgumentNullException(nameof(cart));}
        public bool HasPlayer=>cart.Player!=null;
        public IHomeAwardItemServices AwardItemServices=>cart.AwardItemServices;
        public ItemInfo GetAwardItemInfo(int itemId)=>cart.GetAwardItemInfo(itemId);
        public bool IsIgnoreShowAward(int itemId)=>cart.IsIgnoreShowAward(itemId);
        public bool CanUseItem(int itemId)=>cart.CanUseItem(itemId);
        public void MergeAwardData(List<AwardData> awards)=>cart.MergeAwardData(awards);
        public void EnableAwardItemDetailUseButton(GameObject window)=>cart.EnableAwardItemDetailUseButton(window);
        public void Close(GameObject window)=>cart.Close(window);
    }
}
