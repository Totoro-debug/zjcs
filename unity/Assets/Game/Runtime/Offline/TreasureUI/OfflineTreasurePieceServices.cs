using System;
using System.Collections.Generic;
using System.Linq;
using Zjcs.Offline.Progression;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TreasurePromoteUI;
using Zjcs.Official.TreasureUI;

namespace Zjcs.Offline.TreasureUI
{
    public sealed class OfflineTreasurePieceServices : ITreasurePieceServices,IDisposable
    {
        private readonly OfflineMainlineProgressSession session;
        private readonly OfflineTreasureService cultivation;
        private readonly OfflineTreasureDetailConfiguration configuration;
        private readonly OfflineTreasureCostRules costs;
        private readonly HashSet<int> knownItems;
        public ITreasureIconServices Icons { get; }
        public event Action<IProfessionItemData> OnTreasureAdd;
        public OfflineTreasurePieceServices(OfflineMainlineProgressSession session,OfflineTreasureService cultivation,
            OfflineTreasureCatalog rules,OfflineTreasureDetailConfiguration configuration,ITreasureIconServices icons)
        {
            this.session=session??throw new ArgumentNullException(nameof(session));
            this.cultivation=cultivation??throw new ArgumentNullException(nameof(cultivation));
            this.configuration=configuration??throw new ArgumentNullException(nameof(configuration));
            Icons=icons??throw new ArgumentNullException(nameof(icons));
            costs=new OfflineTreasureCostRules(rules??throw new ArgumentNullException(nameof(rules)),id=>configuration.GetItem(id).Quality);
            knownItems=new HashSet<int>(session.Save.Player.Inventory.Select(item=>item.ItemId));
            Icons.OnItemCountUpdate+=ObserveItem;
        }
        private void ObserveItem(IProfessionItemData item,long previous,object source)
        {
            bool present=session.Save.Player.Inventory.Any(row=>row.ItemId==item.Id);
            bool added=present&&!knownItems.Contains(item.Id);
            if(present)knownItems.Add(item.Id);else knownItems.Remove(item.Id);
            if(added&&configuration.GetItem(item.Id)?.ItemType==305)OnTreasureAdd?.Invoke(item);
        }
        public int GetItemType(int id)=>configuration.GetItem(id).ItemType;
        public int GetTreasureIdByPieceId(int id)=>cultivation.GetTreasureIdByPieceId(id);
        public int CanMergeTreasure(int id)=>cultivation.CanMergeTreasure(id);
        public Dictionary<int,long> GetMergeMaterials(int id)=>costs.GetMergeMaterials(id);
        public long GetUpgradePieceCount(int pieceId)
        {
            int id=cultivation.GetTreasureIdByPieceId(pieceId);
            int star=cultivation.GetItemById(id)?.State.Star??-1;
            return costs.GetUpgradeMaterials(id,star,star+1).TryGetValue(pieceId,out long count)?count:0;
        }
        public bool PieceCanMerge(int pieceId)=>cultivation.PieceCanMerge(pieceId);
        public void Dispose(){Icons.OnItemCountUpdate-=ObserveItem;OnTreasureAdd=null;}
    }
}
