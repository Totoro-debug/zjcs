using System;
using System.Collections.Generic;
using UnityEngine;
using N = Zjcs.Official.NpcAdventureUI;
using P = Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.NpcAdventureUI
{
    public sealed class OfflineNpcSelectionItemContext : P.IProfessionItemIconContext
    {
        readonly N.NpcSelectionAssets assets;
        readonly OfflineNpcSelectionData data;
        readonly Func<long,object> compact;
        readonly Func<string,object> cultureText;
        readonly Func<GameObject,Transform,GameObject> instantiate;
        readonly Action<P.IProfessionItemData,P.IWindowOperator,long,Action<GameObject>> popup;
        public OfflineNpcSelectionItemContext(N.NpcSelectionAssets assets,OfflineNpcSelectionData data,
            P.IProfessionItemPlayer player,P.IProfessionItemColors colors,Func<long,object> compact,
            Func<string,object> cultureText,Func<GameObject,Transform,GameObject> instantiate,
            Action<P.IProfessionItemData,P.IWindowOperator,long,Action<GameObject>> popup)
        {
            this.assets=assets ? assets : throw new ArgumentNullException(nameof(assets));
            this.data=data??throw new ArgumentNullException(nameof(data));
            Player=player??throw new ArgumentNullException(nameof(player));
            Colors=colors??throw new ArgumentNullException(nameof(colors));
            this.compact=compact??throw new ArgumentNullException(nameof(compact));
            this.cultureText=cultureText??throw new ArgumentNullException(nameof(cultureText));
            this.instantiate=instantiate??throw new ArgumentNullException(nameof(instantiate));
            this.popup=popup??throw new ArgumentNullException(nameof(popup));
        }
        public P.ItemIconConfig Config => assets.ItemConfig;
        // The selected native icons are presented without a gray-state request.
        public UnityEngine.Object GrayConfig => null;
        public P.IProfessionItemColors Colors { get; }
        public P.IProfessionItemPlayer Player { get; }
        public P.IProfessionItemInfo GetItemInfo(int id) => data.ItemInfo(id);
        public object Compact(long count) => compact(count);
        public object CultureText(string key) => cultureText(key);
        public string GetItemNameKey(int id) { data.ItemInfo(id);return "item_"+id+"_name"; }
        public bool TryGetSourceData(int id,out IReadOnlyList<P.IProfessionItemSource> sources)
            => throw Unsupported("item-source requests");
        public bool CanMerge(int id,bool recursion) => throw Unsupported("item merge requests");
        public object GetLocationInfos(int id) => throw Unsupported("map item locations");
        public void SetUIGray(UnityEngine.Object config,GameObject target,bool gray) => throw Unsupported("gray-state requests");
        public void SetSoundSwitch(P.ProfessionItemSoundSwitch value,GameObject emitter)
        { if(value!=null && value.idInternal!=0)throw Unsupported("frame sound switches"); }
        public GameObject Instantiate(GameObject prefab,Transform parent,P.EUIInstantiateFlag flag=P.EUIInstantiateFlag.All)
        {
            var root=instantiate(prefab,parent);
            if((flag&P.EUIInstantiateFlag.Position)!=0)root.transform.localPosition=Vector3.zero;
            if((flag&P.EUIInstantiateFlag.Rotation)!=0)root.transform.localRotation=Quaternion.identity;
            if((flag&P.EUIInstantiateFlag.Scale)!=0)root.transform.localScale=Vector3.one;
            if((flag&P.EUIInstantiateFlag.AutoActive)!=0)root.SetActive(true);
            return root;
        }
        public void InstantiateAsync(string prefab,Transform parent,Action<GameObject> callback)
            => throw Unsupported("asynchronous icon effects");
        public void PopupInfoDialog(P.IProfessionItemData item,P.IWindowOperator owner,long required,Action<GameObject> callback)
        { data.ItemInfo(item.Id);popup(item,owner,required,callback); }
        public void PopupInfoDialog(P.IProfessionItemInfo info,P.IWindowOperator owner,long required,Action<GameObject> callback)
            => throw Unsupported("unowned item details");
        static InvalidOperationException Unsupported(string service)
            => new InvalidOperationException("Bind the original service before extending the selected NPC snapshot icon scope: "+service);
    }
}
