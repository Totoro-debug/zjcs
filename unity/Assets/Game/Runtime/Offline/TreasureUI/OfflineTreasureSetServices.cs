using System;
using UnityEngine;
using Zjcs.Offline.Progression;
using Zjcs.Official.TreasurePanelUI;
using Zjcs.Official.TreasureUI;

namespace Zjcs.Offline.TreasureUI
{
    // Resolve the source request's inventory index through the shared durable class-id transaction.
    public sealed class OfflineTreasureSetServices : ITreasureSetServices
    {
        private readonly OfflineTreasureService cultivation;
        private readonly Func<int,bool> isPiece;
        private readonly Action<TreasureCultivationResult> failed;
        private readonly Action<GameObject> showPieceButtons;
        public ITreasureIconServices Icons { get; }
        public OfflineTreasureSetServices(OfflineTreasureService cultivation,ITreasureIconServices icons,
            Func<int,bool> isPiece,Action<TreasureCultivationResult> failed,Action<GameObject> showPieceButtons)
        {
            this.cultivation=cultivation??throw new ArgumentNullException(nameof(cultivation));
            Icons=icons??throw new ArgumentNullException(nameof(icons));
            this.isPiece=isPiece??throw new ArgumentNullException(nameof(isPiece));
            this.failed=failed??throw new ArgumentNullException(nameof(failed));
            this.showPieceButtons=showPieceButtons??throw new ArgumentNullException(nameof(showPieceButtons));
        }
        public bool IsTreasurePiece(int id)=>isPiece(id);
        public int GetPieceIdByTreasureId(int id)=>cultivation.GetPieceIdByTreasureId(id);
        public int GetTreasureIdByPieceId(int id)=>cultivation.GetTreasureIdByPieceId(id);
        public int CanActivateTreasure(int id)=>cultivation.CanActivateTreasure(id);
        public int CanMergeTreasure(int id)=>cultivation.CanMergeTreasure(id);
        public void ActivateTreasure(int id)=>Complete(cultivation.ActivateTreasure(id,
            "treasure-list-activate-"+Guid.NewGuid().ToString("N"),DateTimeOffset.UtcNow.ToUnixTimeSeconds()));
        public void MergeTreasure(int id)=>Complete(cultivation.MergeTreasure(id,
            "treasure-list-merge-"+Guid.NewGuid().ToString("N"),DateTimeOffset.UtcNow.ToUnixTimeSeconds()));
        private void Complete(TreasureCultivationResult result){if(!result.IsApplied)failed(result);}
        public void ShowPieceDialogButtons(GameObject dialog)=>showPieceButtons(dialog);
    }
}
