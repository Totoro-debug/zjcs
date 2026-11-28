using UnityEngine;
using Zjcs.Official.TreasureUI;

namespace Zjcs.Official.TreasurePanelUI
{
    public interface ITreasureSetActor
    {
        void ConfigureSet(ITreasureSetServices services);
    }

    // Original parser/helper/request boundaries. The enclosing window owns the fragment detail popup.
    public interface ITreasureSetServices
    {
        ITreasureIconServices Icons { get; }
        bool IsTreasurePiece(int id);
        int GetPieceIdByTreasureId(int id);
        int GetTreasureIdByPieceId(int id);
        int CanActivateTreasure(int id);
        int CanMergeTreasure(int id);
        void ActivateTreasure(int id);
        void MergeTreasure(int id);
        void ShowPieceDialogButtons(GameObject dialog);
    }
}
