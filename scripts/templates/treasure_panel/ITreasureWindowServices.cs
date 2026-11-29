using System;
using System.Collections.Generic;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TreasureCultivation;
using Zjcs.Official.TreasureUI;

namespace Zjcs.Official.TreasurePanelUI
{
    public interface ITreasureWindowActor
    {
        void ConfigureWindow(ITreasureWindowServices services);
    }
    public interface ITreasureWindowServices
    {
        ITreasureIconServices Icons { get; }
        event Action OnSetupTreasureSlot;
        bool IsTreasureInSlot(int id);
    }
    public interface ITreasureCollectionTipActor
    {
        void ConfigureCollectionTips(ITreasureCollectionTipServices services);
    }
    public interface ITreasureCollectionTipServices
    {
        ITreasureIconServices Icons { get; }
        bool AnyTreasureTip(List<TreasureRedDotEnum> types,bool autoMerge,bool autoAwake);
        bool PieceTip(int element);
        bool IsAnyTipInventoryItem(IProfessionItemData item);
    }
    public interface IAchievementTypePanelServices
    {
        AchievementPanelKey CreateKey(int achievementType,string jsonParam);
        IAchievementPanelSource Source { get; }
    }
}
