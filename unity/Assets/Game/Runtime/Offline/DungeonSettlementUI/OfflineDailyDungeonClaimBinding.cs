using System;
using UnityEngine;
using Zjcs.Official.DungeonSettlementUI;

namespace Zjcs.Offline.DungeonSettlementUI
{
    public sealed class OfflineDailyDungeonClaimBinding : MonoBehaviour
    {
        private OfflineDailyDungeonPublicClaimSession session;
        public void Bind(DailyDungeonCostMoneyContent control, OfflineDailyDungeonPublicClaimSession value,
            DailyDungeonClaimBattleInfo battle, DailyDungeonClaimResultInfo result)
        {
            if(session!=null)throw new InvalidOperationException("This native claim control already owns a session.");
            if(control.isActiveAndEnabled)throw new InvalidOperationException("Bind native claim services before activation.");
            session=value??throw new ArgumentNullException(nameof(value));
            control.Host=session;control.Init(battle,result);
        }
        private void Update()=>session?.Refresh();
        private void OnDestroy(){session?.Dispose();session=null;}
    }
}
