using System;
using System.Collections.Generic;
using System.Linq;
using Zjcs.Offline.Progression;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TreasureCultivation;
using Zjcs.Official.TreasurePanelUI;
using Zjcs.Official.TreasureUI;

namespace Zjcs.Offline.TreasureUI
{
    public sealed class OfflineTreasureWindowServices:ITreasureWindowServices,ITreasureCollectionTipServices
    {
        private readonly OfflineTreasureSlotService slots;
        private readonly OfflineTreasureTipService tips;
        private readonly HashSet<int> materials;
        public ITreasureIconServices Icons { get; }
        public event Action OnSetupTreasureSlot
        {
            add=>slots.OnSetupTreasureSlot+=value;
            remove=>slots.OnSetupTreasureSlot-=value;
        }
        public OfflineTreasureWindowServices(OfflineTreasureSlotService slots,ITreasureIconServices icons,
            OfflineTreasureTipService tips,OfflineTreasureCatalog rules)
        {
            this.slots=slots??throw new ArgumentNullException(nameof(slots));
            Icons=icons??throw new ArgumentNullException(nameof(icons));
            this.tips=tips??throw new ArgumentNullException(nameof(tips));
            if(rules==null)throw new ArgumentNullException(nameof(rules));
            materials=new HashSet<int>(rules.UpgradeMaterials.SelectMany(row=>row.Materials).Select(row=>row.ItemId)
                .Concat(rules.LevelUpMaterials.SelectMany(row=>row.Materials).Select(row=>row.ItemId)));
        }
        public bool IsTreasureInSlot(int id)=>slots.Snapshot().IsTreasureInSlot(id);
        public bool AnyTreasureTip(List<TreasureRedDotEnum> types,bool autoMerge,bool autoAwake)
            =>tips.Query().AnyTreasureRedDot(types,autoMerge,autoAwake);
        public bool PieceTip(int element)=>tips.Query().TreasurePieceRedDot((Zjcs.Official.TreasureSlots.ElementType)element);
        public bool IsAnyTipInventoryItem(IProfessionItemData item)
            =>tips.Catalog.Get(item.Info.ClassId)?.Type==306||materials.Contains(item.Id);
    }
}
