using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using N = Zjcs.Official.NpcAdventureUI;
using P = Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.NpcAdventureUI
{
    // The selected native manager configuration maps None to ItemIconEmpty and
    // all four selected skill types to ItemIconSkill. Reuse the original pool
    // lifecycle; the window supplies its real player, popup and resource services.
    public sealed class OfflineNpcSelectionIconManager : N.IItemIconManager, IDisposable
    {
        readonly N.NpcSelectionAssets assets;
        readonly P.IProfessionItemIconContext items;
        readonly P.IProfessionSkillIconBindings skills;
        readonly P.IItemIconAttachmentManager attachments;
        readonly Action<GameObject> bindWidgets;
        readonly Func<GameObject,Transform,GameObject> instantiate;
        readonly P.GameObjectPool<P.ItemIcon> skillPool,emptyPool;
        readonly Dictionary<P.ItemIcon,P.GameObjectPool<P.ItemIcon>> borrowed=new Dictionary<P.ItemIcon,P.GameObjectPool<P.ItemIcon>>();
        bool disposed;
        public int BorrowedCount => borrowed.Count;
        public OfflineNpcSelectionIconManager(N.NpcSelectionAssets assets,Transform lifetime,
            P.IProfessionItemIconContext items,P.IProfessionSkillIconBindings skills,P.IItemIconAttachmentManager attachments,
            Action<GameObject> bindWidgets,Func<GameObject,Transform,GameObject> instantiate)
        {
            this.assets=assets ? assets : throw new ArgumentNullException(nameof(assets));
            this.items=items??throw new ArgumentNullException(nameof(items));
            this.skills=skills??throw new ArgumentNullException(nameof(skills));
            this.attachments=attachments??throw new ArgumentNullException(nameof(attachments));
            this.bindWidgets=bindWidgets??throw new ArgumentNullException(nameof(bindWidgets));
            this.instantiate=instantiate??throw new ArgumentNullException(nameof(instantiate));
            if(!lifetime)throw new ArgumentNullException(nameof(lifetime));
            skillPool=new P.GameObjectPool<P.ItemIcon>(lifetime,(slot,_,active)=>Create(assets.SkillIconPrefab,slot,active),"NpcSelectionSkill");
            emptyPool=new P.GameObjectPool<P.ItemIcon>(lifetime,(slot,_,active)=>Create(assets.EmptyIconPrefab,slot,active),"NpcSelectionEmpty");
        }
        GameObject Create(GameObject prefab,Transform parent,bool active)
        {
            var root=instantiate(prefab,parent);
            if(root.activeInHierarchy)throw new InvalidOperationException("Inject current native skill icons before activation.");
            bindWidgets(root);
            foreach(var icon in root.GetComponentsInChildren<P.ItemIcon>(true))icon.Bind(items);
            foreach(var icon in root.GetComponentsInChildren<P.ItemIconSkill>(true))icon.Configure(skills);
            foreach(var star in root.GetComponentsInChildren<P.SkillStarInfo>(true))star.Configure(skills);
            foreach(var attachment in root.GetComponentsInChildren<P.ItemIconAttachment>(true))attachment.Bind(attachments);
            root.SetActive(active);return root;
        }
        public P.ItemIcon GetIcon(P.IProfessionItemData data,Transform parent)
        {
            if(disposed)throw new ObjectDisposedException(nameof(OfflineNpcSelectionIconManager));
            var pool=data==null ? emptyPool : skillPool;
            var icon=pool.Borrow(parent,false);
            if(!borrowed.TryAdd(icon,pool))throw new InvalidOperationException("A native selector icon was borrowed twice.");
            var prefab=data==null ? assets.EmptyIconPrefab : assets.SkillIconPrefab;
            CopyRect((RectTransform)icon.transform,(RectTransform)prefab.transform);
            icon.SetUIGray(false);
            icon.Init(data);
            icon.gameObject.SetActive(true);
            return icon;
        }
        public void RecycleIcon(P.ItemIcon icon)
        {
            if(!icon)return;
            if(!borrowed.TryGetValue(icon,out var pool))throw new InvalidOperationException("Return only an icon borrowed by this selector.");
            borrowed.Remove(icon);pool.Return(icon);
        }
        static void CopyRect(RectTransform target,RectTransform source)
        {
            target.anchorMin=source.anchorMin;target.anchorMax=source.anchorMax;target.pivot=source.pivot;
            target.sizeDelta=source.sizeDelta;target.localRotation=source.localRotation;
            target.localScale=Vector3.one;target.localPosition=Vector3.zero;
        }
        public void Dispose()
        {
            if(disposed)return;
            foreach(var icon in borrowed.Keys.ToArray())RecycleIcon(icon);
            disposed=true;skillPool.Destory();emptyPool.Destory();
        }
    }
}
