using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Combat.Official;
using Zjcs.Offline.Progression;
using Zjcs.Presentation.Combat;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private BattlePreparation battlePreparation;
        private BattlePreparation Preparation => battlePreparation ??= BattlePreparation.Create(this);

        private class BattlePreparation
        {
            protected readonly OfficialMainlineMapRuntime Host;

            protected BattlePreparation(OfficialMainlineMapRuntime host) => Host = host;

            public static BattlePreparation Create(OfficialMainlineMapRuntime host) =>
                host.mapClassId == 12 ? new MountainBattlePreparation(host) : new BattlePreparation(host);

            public (float level, int subRank)? MonsterScaling(Map10RuntimeEntity entity, Map10RuntimeStage stage)
            {
                var custom = ResolveMonsterScaling(entity, stage);
                if (custom.HasValue) return custom;
                if (stage.AwardUsePlayerLevelAndSubRank)
                    return (Host.progression.Player.Level, Host.progression.Player.SubRank);
                return null;
            }

            public void AddAssistUnits(Map10RuntimeEntity entity, FightBattleCheckpoint checkpoint,
                Map10RuntimeBattleScene scene, Map10RuntimeFactionInfo faction, int moveMask,
                IReadOnlyList<int> selectedNpcIds)
            {
                if (!TryAddSpecialAssist(entity, checkpoint, scene, faction, moveMask))
                    Host.AddMainlineAssistNpcUnits(checkpoint, scene, faction, moveMask, selectedNpcIds);
            }

            public virtual bool UsesStandardAssist(Map10RuntimeEntity entity) => true;

            public virtual OfficialBattleMonsterPortraitCatalog LoadMonsterPortraits() =>
                OfficialBattleMonsterPortraitCatalog.TryLoadDefault();

            public virtual IOfficialBattleNativeModel CreateNativeNpc(FightBattleUnitState unit) => null;

            protected virtual (float level, int subRank)? ResolveMonsterScaling(
                Map10RuntimeEntity entity, Map10RuntimeStage stage) => null;

            protected virtual bool TryAddSpecialAssist(Map10RuntimeEntity entity, FightBattleCheckpoint checkpoint,
                Map10RuntimeBattleScene scene, Map10RuntimeFactionInfo faction, int moveMask) => false;
        }

        private sealed class MountainBattlePreparation : BattlePreparation
        {
            public MountainBattlePreparation(OfficialMainlineMapRuntime host) : base(host) { }

            public override bool UsesStandardAssist(Map10RuntimeEntity entity) => Host.FindMap12Stele(entity) == null;

            public override OfficialBattleMonsterPortraitCatalog LoadMonsterPortraits() =>
                Resources.Load<OfficialBattleMonsterPortraitCatalog>(Host.MapResource("monster-portraits"));

            public override IOfficialBattleNativeModel CreateNativeNpc(FightBattleUnitState unit) =>
                unit != null && unit.Id != 1 && OfficialMap12NpcBattleModelView.HasBinding(unit.MonsterId)
                    ? new OfficialMap12NpcBattleModelView(unit.MonsterId, Host.battleRoot, "Map12BattleNpc_" + unit.Id)
                    : null;

            protected override (float level, int subRank)? ResolveMonsterScaling(
                Map10RuntimeEntity entity, Map10RuntimeStage stage)
            {
                if (entity?.PlacementId == 3501 && stage.Id == 102)
                {
                    Host.LoadMap12BuildingOperations();
                    OfficialMap12Building building = Host.map12Buildings.Buildings
                        .Single(value => value.PlacementId == entity.PlacementId);
                    var level = Host.Map12BuildingLevel(building);
                    return (level.level + building.StageLevelAdd, level.subRank);
                }
                var stele = Host.FindMap12Stele(entity);
                if (stele != null) return (stele.RegionLevel, stele.RegionSubRank);
                return null;
            }

            protected override bool TryAddSpecialAssist(Map10RuntimeEntity entity, FightBattleCheckpoint checkpoint,
                Map10RuntimeBattleScene scene, Map10RuntimeFactionInfo faction, int moveMask)
            {
                var stele = Host.FindMap12Stele(entity);
                if (stele == null) return false;
                Host.AddMap12SteleNpcUnits(checkpoint, scene, faction, moveMask, stele);
                return true;
            }
        }
    }
}
