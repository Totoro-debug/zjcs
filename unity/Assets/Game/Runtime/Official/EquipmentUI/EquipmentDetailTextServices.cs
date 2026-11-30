using System;

namespace Zjcs.Official.EquipmentUI
{
    // LanguageUtils/LanguageManager inputs for the original equipment controls.
    // The owning formal equipment service resolves these from pinned tables.
    public interface IEquipmentDetailTextServices
    {
        string SeasonNameByRank(int rank);
        string ItemName(int itemId);
        string SuitName(int suitId);
        string SuitNameKey(int suitId);
        string Format(string key, params object[] arguments);
    }
}
