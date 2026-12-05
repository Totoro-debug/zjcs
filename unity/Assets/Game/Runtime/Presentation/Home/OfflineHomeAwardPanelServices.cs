using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeAwardUI;
using Zjcs.Official.HomeCartWindowsUI;

namespace Zjcs.Presentation.Home
{
    // This boundary presents committed rewards; the transaction and icon owner
    // keep the actual save and its specialized item factory.
    public sealed class OfflineHomeAwardPanelServices:IHomeAwardPanelServices
    {
        readonly Func<bool> hasPlayer;
        readonly IHomeAwardItemServices items;
        readonly Func<int,bool> ignored,canUse;
        readonly Action<GameObject> enableUse,close;
        public OfflineHomeAwardPanelServices(Func<bool> hasPlayer,IHomeAwardItemServices items,
            Func<int,bool> ignored,Func<int,bool> canUse,Action<GameObject> enableUse,Action<GameObject> close)
        {
            this.hasPlayer=hasPlayer??throw new ArgumentNullException(nameof(hasPlayer));
            this.items=items??throw new ArgumentNullException(nameof(items));
            this.ignored=ignored??throw new ArgumentNullException(nameof(ignored));
            this.canUse=canUse??throw new ArgumentNullException(nameof(canUse));
            this.enableUse=enableUse??throw new ArgumentNullException(nameof(enableUse));
            this.close=close??throw new ArgumentNullException(nameof(close));
        }
        public bool HasPlayer=>hasPlayer();
        public IHomeAwardItemServices AwardItemServices=>items;
        public ItemInfo GetAwardItemInfo(int id)=>items.GetItemInfo(id);
        public bool IsIgnoreShowAward(int id)=>ignored(id);
        public bool CanUseItem(int id)=>canUse(id);
        public void MergeAwardData(List<AwardData> awards)=>HomeAwardFormula.MergeItemAndSort(awards);
        public void EnableAwardItemDetailUseButton(GameObject window)=>enableUse(window);
        public void Close(GameObject window)=>close(window);
    }
}
