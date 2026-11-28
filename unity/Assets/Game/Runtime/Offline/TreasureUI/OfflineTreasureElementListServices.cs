using System;
using System.Collections.Generic;
using Zjcs.Offline.Progression;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TreasurePanelUI;
using Zjcs.Official.TreasureProperties;
using D=Zjcs.Official.TreasurePanelData;

namespace Zjcs.Offline.TreasureUI
{
    // Original list reads the same saved player as its icons, cultivation, slots and property view.
    public sealed class OfflineTreasureElementListServices:ITreasureElementListServices,D.ITreasureElementComparerSource
    {
        private readonly OfflineMainlineProgressSession session;
        private readonly OfflineTreasureTipService tips;
        private readonly OfflineTreasureSlotService slots;
        private readonly OfflineTreasureIconServices icons;
        private readonly ITreasurePropertyTables tables;
        private readonly D.ITreasurePanelDataSource catalog;
        private readonly Func<string,bool> containsLanguageKey;
        private readonly Action<string> setSortLabel;
        public D.OfficialTreasurePanelComparer Comparer {get;}
        public OfflineTreasureElementListServices(OfflineMainlineProgressSession session,OfflineTreasureTipService tips,
            OfflineTreasureSlotService slots,OfflineTreasureIconServices icons,ITreasurePropertyTables tables,
            OfflineTreasurePanelServices panel,Func<string,bool> containsLanguageKey,Action<string> setSortLabel)
        {
            this.session=session??throw new ArgumentNullException(nameof(session));
            this.tips=tips??throw new ArgumentNullException(nameof(tips));this.slots=slots??throw new ArgumentNullException(nameof(slots));
            this.icons=icons??throw new ArgumentNullException(nameof(icons));this.tables=tables??throw new ArgumentNullException(nameof(tables));
            catalog=panel??throw new ArgumentNullException(nameof(panel));
            this.containsLanguageKey=containsLanguageKey??throw new ArgumentNullException(nameof(containsLanguageKey));
            this.setSortLabel=setSortLabel??throw new ArgumentNullException(nameof(setSortLabel));
            Comparer=new D.OfficialTreasurePanelComparer(this){
                // Bind the original two-argument overload; its qualification semantics differ from the capped red-dot overload.
                OnCheckUpgradeTreasure=(item,autoMerge)=>tips.Query().TreasureCanUpgrade(tips.Cultivation.GetItemById(item.Id),autoMerge),
                OnCheckWakeUpTreasure=(item,autoMerge)=>tips.Query().TreasureCanWakeup(tips.Cultivation.GetItemById(item.Id),autoMerge)
            };
        }
        public IEnumerable<IProfessionItemData> FindItemsByType(int type)
        {
            foreach(var row in session.Save.Player.Inventory)
                if(catalog.GetItemInfo(row.ItemId)?.ItemType==(D.ItemType)type)yield return icons.GetItemById(row.ItemId);
        }
        public int GetElement(int id)=>icons.GetElement(id);
        public int GetItemType(int id)=>(int)catalog.GetItemInfo(id).ItemType;
        public bool PieceCanMerge(int pieceId)=>tips.Cultivation.PieceCanMerge(pieceId);
        public bool IsTreasureInSlot(int id)=>slots.Snapshot().GetTreasureInSlotIndex(id)>=0;
        public int GetTreasureIdByPieceId(int pieceId)=>tips.Cultivation.GetTreasureIdByPieceId(pieceId);
        public TreasureInfo GetTreasure(int id)=>tables.GetTreasure(id);
        int D.ITreasureElementComparerSource.GetFirstLevelProp(int id)=>tables.GetTreasure(id).LevelPropTypes[0];
        private D.PanelItem View(IProfessionItemData item)=>item==null?null:new D.PanelItem{
            Id=item.Id,Count=item.Count,Info=catalog.GetItemInfo(item.Info.ClassId),State=icons.GetState(item)};
        public int CompareQuality(IProfessionItemData x,IProfessionItemData y,bool reverse)=>Comparer.TreasurePanelComparerQualityPriorityByIsReverse(View(x),View(y),reverse);
        public int CompareProp(IProfessionItemData x,IProfessionItemData y,bool reverse)=>Comparer.TreasurePanelComparerPropPriorityByIsReverse(View(x),View(y),reverse);
        public bool ContainsLanguageKey(string key)=>containsLanguageKey(key);
        public void SetSortLabel(string key)=>setSortLabel(key);
    }
}
