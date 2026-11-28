using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TreasureUI;

namespace Zjcs.Official.TreasurePanelUI
{
    public interface ITreasurePanelActor
    {
        void Configure(ITreasurePanelServices services);
    }

    public interface ITreasurePanelServices
    {
        ITreasureIconServices Icons { get; }
        event Action<IProfessionItemData> OnTreasureAdd;
        List<TreasureRowData> TreasureSummaryDatum { get; }
        List<int> TreasurePiecesDatum { get; }
        void RefreshTreasures();
        GameObject InstantiateItem(GameObject prefab, Transform parent);
    }
}
