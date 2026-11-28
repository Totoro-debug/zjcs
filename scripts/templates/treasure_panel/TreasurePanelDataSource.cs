using System.Collections.Generic;
using Zjcs.Official.TreasureCultivation;

namespace Zjcs.Official.TreasurePanelData
{
    // Window-owned metadata views. Item counts and parameters always come from the saved player.
    public sealed class PanelItemInfo
    {
        public int ClassId;
        public Quality Quality;
        public ElementType ElementType;
        public ItemType ItemType;
        public object PartInfo;
    }
    public sealed class PanelItem
    {
        public int Id;
        public long Count;
        public PanelItemInfo Info;
        public TreasureState State;
    }
    public sealed class PanelSuitInfo
    {
        public int ClassId;
        public PanelItemInfo ItemInfo;
        public List<int> Treasures;
    }
    public interface ITreasurePanelDataSource
    {
        IEnumerable<PanelItemInfo> GetItemsByType(ItemType type);
        IEnumerable<PanelItem> FindItemsByType(ItemType type);
        IEnumerable<PanelSuitInfo> GetSuits();
        int GetSuitClassIdByTreasure(int id);
        PanelItem GetItemById(int id);
        PanelItemInfo GetItemInfo(int id);
        long GetItemAmount(int id);
        long GetTotalPieceRequirement(int pieceId);
        string GetItemNameKey(int id);
    }
}
