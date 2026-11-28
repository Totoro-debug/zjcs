using System.Collections.Generic;

namespace Zjcs.Official.TreasureCultivation
{
    public interface ITreasureBatchResponsePlayer
    {
        TreasureItem GetItemById(int id);
        void TreasureActivateWithoutNortify(TreasureItem item);
        void UpgradeTreasureStarWithoutNortify(TreasureItem item, int count);
        void FireOnTreasureRefresh(TreasureItem item, bool isNew);
        void FireOnTreasureListChanged(List<(TreasureItem, int)> items, TreasureOperationType operation);
    }
}
