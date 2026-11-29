using System;
using System.Collections.Generic;
using System.Linq;
using Zjcs.Offline.Progression;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TreasureCultivation;
using Zjcs.Official.TreasurePanelUI;
using Zjcs.Official.TreasureProperties;
using Zjcs.Official.TreasureUI;
using D=Zjcs.Official.TreasurePanelData;
using S=Zjcs.Official.TreasureSlots;

namespace Zjcs.Offline.TreasureUI
{
    public sealed class OfflineTreasureElementTabServices:ITreasureElementTabServices,IDisposable
    {
        private readonly OfflineTreasureTipService tips;
        private readonly OfflineTreasureSlotService slots;
        private readonly OfflineTreasureIconServices icons;
        private readonly OfflineTreasurePanelServices panel;
        private readonly ITreasurePropertyTables tables;
        private readonly IProfessionPropertyBindings properties;
        private readonly Func<int,long> rawProp;
        private readonly Func<TreasureElementFunction,bool> limited;
        private readonly Func<bool> gachaDisabled;
        private readonly Func<int,string> elementName;
        private readonly Action<int> showError;
        private readonly Action openGacha;
        private readonly Action<TreasureCultivationResult> failed;
        public ITreasureIconServices Icons=>icons;
        public ITreasureElementListServices List {get;}
        public IProfessionImageResourceLoader Images=>properties.Resources;
        public event Action<IProfessionItemData> OnTreasureActive;
        public event Action<IProfessionItemData,bool> OnTreasurePiecesRefresh;
        public event Action OnSetupTreasureSlot {add=>slots.OnSetupTreasureSlot+=value;remove=>slots.OnSetupTreasureSlot-=value;}
        public OfflineTreasureElementTabServices(OfflineMainlineProgressSession session,OfflineTreasureTipService tips,
            OfflineTreasureSlotService slots,OfflineTreasureIconServices icons,ITreasurePropertyTables tables,
            OfflineTreasurePanelServices panel,TreasureElementTab tab,IProfessionPropertyBindings properties,
            Func<int,long> rawProp,Func<TreasureElementFunction,bool> limited,Func<bool> gachaDisabled,
            Func<int,string> elementName,Func<string,bool> containsLanguageKey,Action<int> showError,Action openGacha,
            Action<TreasureCultivationResult> failed)
        {
            this.tips=tips??throw new ArgumentNullException(nameof(tips));this.slots=slots??throw new ArgumentNullException(nameof(slots));
            this.icons=icons??throw new ArgumentNullException(nameof(icons));this.tables=tables??throw new ArgumentNullException(nameof(tables));
            this.panel=panel??throw new ArgumentNullException(nameof(panel));this.properties=properties??throw new ArgumentNullException(nameof(properties));
            this.rawProp=rawProp??throw new ArgumentNullException(nameof(rawProp));this.limited=limited??throw new ArgumentNullException(nameof(limited));
            this.gachaDisabled=gachaDisabled??throw new ArgumentNullException(nameof(gachaDisabled));this.elementName=elementName??throw new ArgumentNullException(nameof(elementName));
            this.showError=showError??throw new ArgumentNullException(nameof(showError));this.openGacha=openGacha??throw new ArgumentNullException(nameof(openGacha));
            this.failed=failed??throw new ArgumentNullException(nameof(failed));
            if(!tab)throw new ArgumentNullException(nameof(tab));
            List=new OfflineTreasureElementListServices(session,tips,slots,icons,tables,panel,containsLanguageKey,
                key=>tab.MultiLayerItemPanel.FilterSortPanel.SwitchBtnText.SetKey(key));
            tips.Cultivation.OnTreasureActive+=Active;icons.OnItemCountUpdate+=PieceCount;
        }
        private void Active(TreasureItem item)=>OnTreasureActive?.Invoke(icons.GetItemById(item.Id));
        private void PieceCount(IProfessionItemData item,long previous,object source)
        {if(tips.Catalog.Get(item.Info.ClassId)?.Type==306)OnTreasurePiecesRefresh?.Invoke(item,previous==0);}
        public bool AutoMergeWhenLevelUp=>tips.AutoMergeWhenLevelUp;
        public bool AwakeAutoMergeEnable=>icons.AwakeAutoMergeEnable;
        public int GetPieceIdByTreasureId(int id)=>tips.Cultivation.GetPieceIdByTreasureId(id);
        public int CanMergeTreasure(int id)=>tips.Cultivation.CanMergeTreasure(id);
        public bool TreasureRedDot(IProfessionItemData item,List<TreasureRedDotEnum> types,out TreasureRedDotEnum type,bool autoMerge,bool autoMergeAwake)
            =>tips.Query().TreasureRedDot(tips.Cultivation.GetItemById(item.Id),types,out type,autoMerge,autoMergeAwake);
        public bool TreasureRedDot(int element,List<TreasureRedDotEnum> types,bool autoMerge,bool autoMergeUpgrade,bool canUseCommonMaterial)
            =>tips.Query().TreasureRedDot((S.ElementType)element,types,autoMerge,autoMergeUpgrade,canUseCommonMaterial);
        public bool TreasurePieceRedDot(int element)=>tips.Query().TreasurePieceRedDot((S.ElementType)element);
        public bool ShowElementTip(int element,List<TreasureRedDotEnum> types,bool autoMerge,bool autoAwake)
            =>tips.Query().TreasureRedDot((S.ElementType)element,types,autoMerge,autoAwake);
        public bool IsFunctionLimit(TreasureElementFunction function)=>limited(function);
        public bool SkillGachaDisabled=>gachaDisabled();
        public int GetTreasureCount(int element)=>((D.ITreasurePanelDataSource)panel).GetItemsByType(D.ItemType.Treasure).Count(row=>(int)row.ElementType==element);
        public int GetOwnedTreasureCount(int element)=>panel.Data.TreasureElementCount.TryGetValue((D.ElementType)element,out int count)?count:0;
        public int GetSlotCount(int element)=>slots.Snapshot().GetTreasureElementSlotData((S.ElementType)element)?.TreasureSlots.Count??0;
        public long GetRawProp(int property)=>rawProp(property);
        public string GetSmallIcon(int property)=>properties.GetProperty((ProfessionPropertyType)property).SmallIcon;
        public string GetElementName(int element)=>elementName(element);
        public void FastActivate(int element)=>Complete(tips.Cultivation.FastActivateTreasures(element,"treasure-element-activate-"+Guid.NewGuid().ToString("N"),DateTimeOffset.UtcNow.ToUnixTimeSeconds()));
        public void FastPromotion(int element)=>Complete(tips.Cultivation.FastPromoteTreasures(element,"treasure-element-promote-"+Guid.NewGuid().ToString("N"),DateTimeOffset.UtcNow.ToUnixTimeSeconds()));
        private void Complete(TreasureCultivationResult result){if(!result.IsApplied&&result.Status!=ProgressionResultStatus.Unchanged)failed(result);}
        public void ShowError(int code)=>showError(code);
        public void OpenGacha()=>openGacha();
        public void Dispose(){tips.Cultivation.OnTreasureActive-=Active;icons.OnItemCountUpdate-=PieceCount;OnTreasureActive=null;OnTreasurePiecesRefresh=null;}
    }
}
