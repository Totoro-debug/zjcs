using System;
using System.Collections.Generic;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TreasureCultivation;
using Zjcs.Official.TreasureUI;

namespace Zjcs.Official.TreasurePanelUI
{
    public interface ITreasureElementTabActor
    {
        void ConfigureElement(ITreasureElementTabServices services);
    }
    public interface ITreasureElementTabServices
    {
        ITreasureIconServices Icons { get; }
        ITreasureElementListServices List { get; }
        IProfessionImageResourceLoader Images { get; }
        event Action<IProfessionItemData> OnTreasureActive;
        event Action<IProfessionItemData,bool> OnTreasurePiecesRefresh;
        event Action OnSetupTreasureSlot;
        bool AutoMergeWhenLevelUp { get; }
        bool AwakeAutoMergeEnable { get; }
        int GetPieceIdByTreasureId(int id);
        int CanMergeTreasure(int id);
        bool TreasureRedDot(IProfessionItemData item,List<TreasureRedDotEnum> types,out TreasureRedDotEnum type,bool autoMerge,bool autoMergeAwake);
        bool TreasureRedDot(int element,List<TreasureRedDotEnum> types,bool autoMerge,bool autoMergeUpgrade,bool canUseCommonMaterial);
        bool TreasurePieceRedDot(int element);
        bool ShowElementTip(int element,List<TreasureRedDotEnum> types,bool autoMerge,bool autoAwake);
        bool IsFunctionLimit(TreasureElementFunction function);
        bool SkillGachaDisabled { get; }
        int GetTreasureCount(int element);
        int GetOwnedTreasureCount(int element);
        int GetSlotCount(int element);
        long GetRawProp(int property);
        string GetSmallIcon(int property);
        string GetElementName(int element);
        void FastActivate(int element);
        void FastPromotion(int element);
        void ShowError(int code);
        void OpenGacha();
    }
}
