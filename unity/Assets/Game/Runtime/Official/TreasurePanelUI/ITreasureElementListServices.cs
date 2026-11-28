using System.Collections.Generic;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TreasureProperties;

namespace Zjcs.Official.TreasurePanelUI
{
    public interface ITreasureElementListServices
    {
        IEnumerable<IProfessionItemData> FindItemsByType(int type);
        int GetElement(int id);
        int GetItemType(int id);
        bool PieceCanMerge(int pieceId);
        bool IsTreasureInSlot(int id);
        int GetTreasureIdByPieceId(int pieceId);
        TreasureInfo GetTreasure(int id);
        int CompareQuality(IProfessionItemData x,IProfessionItemData y,bool reverse);
        int CompareProp(IProfessionItemData x,IProfessionItemData y,bool reverse);
        bool ContainsLanguageKey(string key);
        void SetSortLabel(string key);
    }
}
