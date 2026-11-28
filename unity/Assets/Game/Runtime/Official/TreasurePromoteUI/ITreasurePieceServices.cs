using System;
using System.Collections.Generic;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TreasureUI;

namespace Zjcs.Official.TreasurePromoteUI
{
    // Shared original fragment icon/red-dot queries; independent of the cultivation window.
    public interface ITreasurePieceServices
    {
        ITreasureIconServices Icons { get; }
        event Action<IProfessionItemData> OnTreasureAdd;
        int GetItemType(int itemId);
        int GetTreasureIdByPieceId(int pieceId);
        int CanMergeTreasure(int itemId);
        Dictionary<int,long> GetMergeMaterials(int itemId);
        long GetUpgradePieceCount(int pieceClassId);
        bool PieceCanMerge(int pieceClassId);
    }
}
