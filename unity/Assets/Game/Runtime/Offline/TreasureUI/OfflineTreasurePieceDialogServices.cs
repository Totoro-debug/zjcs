using System;
using System.Collections.Generic;
using System.Linq;
using Zjcs.Offline.Progression;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TreasureDetailUI;
using Zjcs.Official.TreasurePromoteUI;

namespace Zjcs.Offline.TreasureUI
{
    public sealed class OfflineTreasurePieceDialogServices : ITreasurePieceDialogServices, IDisposable
    {
        readonly OfflineTreasureService cultivation;
        readonly OfflineTreasureCatalog rules;
        readonly OfflineTreasureDetailConfiguration configuration;
        readonly OfflineTreasureCostRules costs;
        readonly Action<TreasureCultivationResult> failed;
        readonly OfflineTreasurePieceServices pieces;
        public Zjcs.Official.TreasureUI.ITreasureIconServices Icons=>pieces.Icons;
        public event Action<IProfessionItemData> OnTreasureAdd {add=>pieces.OnTreasureAdd+=value;remove=>pieces.OnTreasureAdd-=value;}
        public int MoneyId {get;}
        public OfflineTreasurePieceDialogServices(OfflineTreasureService cultivation, OfflineTreasureCatalog rules,
            OfflineTreasureDetailConfiguration configuration, OfflineMainlineProgressSession profile, OfflineTreasureIconServices icons,
            int moneyId, Action<TreasureCultivationResult> failed)
        {
            this.cultivation=cultivation??throw new ArgumentNullException(nameof(cultivation));
            this.rules=rules??throw new ArgumentNullException(nameof(rules));
            this.configuration=configuration??throw new ArgumentNullException(nameof(configuration));
            if(moneyId<=0)throw new ArgumentOutOfRangeException(nameof(moneyId));
            MoneyId=moneyId;
            this.failed=failed??throw new ArgumentNullException(nameof(failed));
            costs=new OfflineTreasureCostRules(rules,id=>configuration.GetItem(id).Quality);
            pieces=new OfflineTreasurePieceServices(profile,cultivation,rules,configuration,icons);
        }
        public IProfessionItemInfo GetItemInfo(int id)=>configuration.GetItem(id);
        public int GetItemType(int id)=>pieces.GetItemType(id);
        public int GetTreasureIdByPieceId(int id)=>cultivation.GetTreasureIdByPieceId(id);
        public int GetMaxStar(int id)=>rules.GetTreasure(id).StarMax;
        public int CanMergeTreasure(int id)=>pieces.CanMergeTreasure(id);
        public Dictionary<int,long> GetMergeMaterials(int id)=>pieces.GetMergeMaterials(id);
        public long GetUpgradePieceCount(int id)=>pieces.GetUpgradePieceCount(id);
        public bool PieceCanMerge(int id)=>pieces.PieceCanMerge(id);
        public void Dispose()=>pieces.Dispose();
        public TreasurePieceMergeRule GetMergeRule(Quality quality)
        {
            var row=rules.GetUpgradeRule((int)quality,0);
            return new TreasurePieceMergeRule { PieceCount=row.PieceCount,
                Materials=row.Materials.ToDictionary(item=>item.ItemId,item=>item.Count) };
        }
        public long GetStarUpPiece(int id,int star)=>costs.GetUpgradeMaterials(id,star,star+1)
            .TryGetValue(cultivation.GetPieceIdByTreasureId(id),out long count)?count:0;
        public void MergeTreasure(int id,Action complete)
        {
            var result=cultivation.MergeTreasure(id,"treasure-piece-merge-"+Guid.NewGuid().ToString("N"),DateTimeOffset.UtcNow.ToUnixTimeSeconds());
            if(result.IsApplied)complete?.Invoke();else failed(result);
        }
    }
}
