using System;
using System.Linq;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.ItemFilterListUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TreasurePanelUI;
using Zjcs.Official.TreasurePromoteUI;

namespace Zjcs.Offline.TreasureUI
{
    // One injection path for authored page trees, recycled list rows and dynamic cells.
    // The caller owns page services and destroys the page before releasing this factory.
    public sealed class OfflineTreasurePanelBinding:IDisposable
    {
        private readonly GameObject staging;
        private readonly IProfessionItemIconContext context;
        private readonly Zjcs.Official.TreasureUI.ITreasureIconServices icons;
        private readonly IItemIconAttachmentManager attachments;
        private readonly ITreasurePieceServices pieces;
        private readonly ITreasureSetServices sets;
        private readonly ITreasurePanelServices panel;
        private readonly IProfessionUpgradeBindings common;
        private readonly Func<string,string> localize;
        private readonly Func<TMP_FontAsset> font;
        private readonly IProfessionSoundHost sound;
        private bool disposed;

        public OfflineTreasurePanelBinding(Transform owner,IProfessionItemIconContext context,
            Zjcs.Official.TreasureUI.ITreasureIconServices icons,IItemIconAttachmentManager attachments,
            ITreasurePieceServices pieces,ITreasureSetServices sets,ITreasurePanelServices panel,
            IProfessionUpgradeBindings common,Func<string,string> localize,Func<TMP_FontAsset> font,IProfessionSoundHost sound)
        {
            if(!owner)throw new ArgumentNullException(nameof(owner));
            this.context=context??throw new ArgumentNullException(nameof(context));
            this.icons=icons??throw new ArgumentNullException(nameof(icons));
            this.attachments=attachments??throw new ArgumentNullException(nameof(attachments));
            this.pieces=pieces??throw new ArgumentNullException(nameof(pieces));
            this.sets=sets??throw new ArgumentNullException(nameof(sets));
            this.panel=panel??throw new ArgumentNullException(nameof(panel));
            this.common=common??throw new ArgumentNullException(nameof(common));
            this.localize=localize??throw new ArgumentNullException(nameof(localize));
            this.font=font??throw new ArgumentNullException(nameof(font));
            this.sound=sound??throw new ArgumentNullException(nameof(sound));
            staging=new GameObject("Treasure native injection",typeof(RectTransform));
            staging.SetActive(false);staging.transform.SetParent(owner,false);
        }

        public GameObject Instantiate(GameObject prefab,Transform parent,bool keepWorld=false)
        {
            if(disposed)throw new ObjectDisposedException(nameof(OfflineTreasurePanelBinding));
            var result=UnityEngine.Object.Instantiate(prefab,staging.transform,false);
            try{Bind(result);result.transform.SetParent(parent,keepWorld);return result;}
            catch{UnityEngine.Object.Destroy(result);throw;}
        }

        public void Bind(GameObject root)
        {
            if(disposed)throw new ObjectDisposedException(nameof(OfflineTreasurePanelBinding));
            OfflineTreasureIconBinding.Bind(root,context,icons,attachments,localize,font);
            foreach(var actor in root.GetComponentsInChildren<MonoBehaviour>(true).OfType<ITreasurePanelActor>())actor.Configure(panel);
            foreach(var actor in root.GetComponentsInChildren<MonoBehaviour>(true).OfType<ITreasureSetActor>())actor.ConfigureSet(sets);
            foreach(var icon in root.GetComponentsInChildren<ItemIconTreasurePiece>(true))icon.Configure(pieces);
            foreach(var dot in root.GetComponentsInChildren<ProfessionRedDotMultiItem>(true))dot.Configure(common);
            foreach(var dot in root.GetComponentsInChildren<TreasureCanMergeRedDotItem>(true))
            {dot.Configure(pieces);((ProfessionPlayerUIBase)dot).Configure(common);}
            foreach(var list in root.GetComponentsInChildren<MultiLayerItemPanel>(true))list.InstantiateItem=Instantiate;
            foreach(var scroll in root.GetComponentsInChildren<LoopScrollRect>(true))scroll.DefaultPrefabSource.InstantiatePrefab=Instantiate;
            foreach(var scroll in root.GetComponentsInChildren<LoopScrollRectMulti>(true))scroll.InstantiatePrefab=Instantiate;
            foreach(var click in root.GetComponentsInChildren<UIClickSound>(true))click.AkEvent.InstanceHost=sound;
        }

        public void Dispose()
        {
            if(disposed)return;disposed=true;UnityEngine.Object.Destroy(staging);
        }
    }
}
