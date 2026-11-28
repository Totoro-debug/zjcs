using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.Progression;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TreasureCultivation;
using Zjcs.Official.TreasurePanelUI;
using Zjcs.Official.TreasureUI;
using D=Zjcs.Official.TreasurePanelData;

namespace Zjcs.Offline.TreasureUI
{
    // A view of the existing durable player. The native panel owns its factory and icon service.
    public sealed class OfflineTreasurePanelServices:ITreasurePanelServices,D.ITreasurePanelDataSource,IDisposable
    {
        [Serializable] private sealed class ItemDefinition {public int ClassId,Quality,ElementType,ItemType;}
        [Serializable] private sealed class SuitDefinition {public int ClassId;public int[] Treasures;}
        [Serializable] private sealed class Definition {public string Manifest;public ItemDefinition[] Items;public SuitDefinition[] Suits;}
        private readonly OfflineMainlineProgressSession session;
        private readonly OfflineTreasureCatalog rules;
        private readonly OfflineTreasureCostRules costs;
        private readonly OfflineTreasureIconServices icons;
        private readonly Func<GameObject,Transform,GameObject> instantiate;
        private readonly Dictionary<int,D.PanelItemInfo> infos;
        private readonly List<D.PanelSuitInfo> suits;
        private bool disposed;
        public D.OfficialTreasurePanelData Data {get;}
        public ITreasureIconServices Icons=>icons;
        public event Action<IProfessionItemData> OnTreasureAdd;
        public List<TreasureRowData> TreasureSummaryDatum=>Data.TreasureSummaryDatum;
        public List<int> TreasurePiecesDatum=>Data.TreasurePiecesDatum;

        public OfflineTreasurePanelServices(OfflineMainlineProgressSession session,OfflineTreasureCatalog rules,
            OfflineTreasureIconServices icons,Func<GameObject,Transform,GameObject> instantiate)
        {
            this.session=session??throw new ArgumentNullException(nameof(session));
            this.rules=rules??throw new ArgumentNullException(nameof(rules));
            this.icons=icons??throw new ArgumentNullException(nameof(icons));
            this.instantiate=instantiate??throw new ArgumentNullException(nameof(instantiate));
            var asset=Resources.Load<TextAsset>("Treasure/treasure-panel-catalog");
            if(!asset)throw new InvalidOperationException("Original treasure panel catalog is absent.");
            var definition=JsonUtility.FromJson<Definition>(asset.text);
            if(definition?.Items==null||definition.Suits==null)throw new FormatException("Original treasure panel catalog is invalid.");
            infos=definition.Items.ToDictionary(row=>row.ClassId,row=>new D.PanelItemInfo{
                ClassId=row.ClassId,Quality=(D.Quality)row.Quality,ElementType=(D.ElementType)row.ElementType,ItemType=(D.ItemType)row.ItemType});
            suits=new List<D.PanelSuitInfo>();
            foreach(var row in definition.Suits)
            {
                var suit=new D.PanelSuitInfo{ClassId=row.ClassId,ItemInfo=infos[row.ClassId],Treasures=new List<int>(row.Treasures)};
                suit.ItemInfo.PartInfo=suit;suits.Add(suit);
            }
            costs=new OfflineTreasureCostRules(rules,id=>(int)infos[id].Quality);
            Data=new D.OfficialTreasurePanelData(this);
            icons.OnTreasureRefresh+=TreasureRefresh;
            icons.OnItemCountUpdate+=ItemCountUpdate;
        }

        public void RefreshTreasures(){EnsureOpen();Data.RefreshTreasures();}
        public GameObject InstantiateItem(GameObject prefab,Transform parent){EnsureOpen();return instantiate(prefab,parent);}
        public void Synchronize(){EnsureOpen();icons.Synchronize();}
        private void EnsureOpen(){if(disposed)throw new ObjectDisposedException(nameof(OfflineTreasurePanelServices));}

        private void TreasureRefresh(IProfessionItemData item,bool isNew)
        {
            if(!infos.TryGetValue(item.Info.ClassId,out var info)||info.ItemType!=D.ItemType.Treasure)return;
            // Preserve the exact wrapper from the original refresh event, including removal-time references.
            void Added(D.PanelItem value)=>OnTreasureAdd?.Invoke(item);
            Data.OnTreasureAdd+=Added;
            try{Data.TreasureRefresh(View(item),isNew);}finally{Data.OnTreasureAdd-=Added;}
        }
        private void ItemCountUpdate(IProfessionItemData item,long previous,object source)
        {
            if(infos.TryGetValue(item.Info.ClassId,out var info)&&info.ItemType==D.ItemType.TreasurePiece)
                Data.ItemCountUpdate(View(item),previous);
        }
        private D.PanelItem View(IProfessionItemData item)=>new D.PanelItem{
            Id=item.Id,Count=item.Count,Info=infos[item.Info.ClassId],State=icons.GetState(item)};
        IEnumerable<D.PanelItemInfo> D.ITreasurePanelDataSource.GetItemsByType(D.ItemType type)=>infos.Values.Where(row=>row.ItemType==type);
        IEnumerable<D.PanelItem> D.ITreasurePanelDataSource.FindItemsByType(D.ItemType type)
        {
            foreach(var row in session.Save.Player.Inventory)
                if(infos.TryGetValue(row.ItemId,out var info)&&info.ItemType==type)yield return Snapshot(row.ItemId,row.Count);
        }
        IEnumerable<D.PanelSuitInfo> D.ITreasurePanelDataSource.GetSuits()=>suits;
        int D.ITreasurePanelDataSource.GetSuitClassIdByTreasure(int id)=>rules.GetSuitByTreasureId(id)?.ClassId??0;
        D.PanelItem D.ITreasurePanelDataSource.GetItemById(int id)
        {
            var stack=session.Save.Player.Inventory.FirstOrDefault(row=>row.ItemId==id);
            return stack==null?null:Snapshot(id,stack.Count);
        }
        private D.PanelItem Snapshot(int id,long count)
        {
            var state=session.Save.Player.CharacterProperties.Treasures.FirstOrDefault(row=>row.ClassId==id);
            return new D.PanelItem{Id=id,Count=count,Info=infos[id],State=state==null?null:new TreasureState{
                Active=state.Active,Star=state.Star,HitCount=state.HitCount}};
        }
        D.PanelItemInfo D.ITreasurePanelDataSource.GetItemInfo(int id)=>infos.TryGetValue(id,out var info)?info:null;
        long D.ITreasurePanelDataSource.GetItemAmount(int id)=>session.InventoryCount(id);
        long D.ITreasurePanelDataSource.GetTotalPieceRequirement(int pieceId)
        {
            int id=rules.GetTreasureIdByPieceId(pieceId);
            var result=costs.GetUpgradeMaterials(id,-1,rules.GetTreasure(id).StarMax);
            return result.TryGetValue(pieceId,out long count)?count:0;
        }
        string D.ITreasurePanelDataSource.GetItemNameKey(int id)=>"item_"+id+"_name";
        public void Dispose()
        {
            if(disposed)return;
            icons.OnTreasureRefresh-=TreasureRefresh;icons.OnItemCountUpdate-=ItemCountUpdate;
            OnTreasureAdd=null;disposed=true;
        }
    }
}
