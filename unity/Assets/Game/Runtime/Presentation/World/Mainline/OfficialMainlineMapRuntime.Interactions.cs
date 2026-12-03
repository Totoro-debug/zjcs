using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using Zjcs.Offline.Equipment;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Combat.Official;
using Zjcs.Offline.Progression;
using Zjcs.Offline.Skills;
using Zjcs.Offline.State;
using Zjcs.Offline.World;
using Zjcs.Presentation.Combat;
using Zjcs.Presentation.Character;
using Zjcs.Presentation.Commerce;
using Zjcs.Presentation.OfflineWorld;
using Zjcs.Official.World;
using Zjcs.Official.WorldUI;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private EntityInteractionFlow interactionFlow;

        private void Interact(Map10RuntimeEntity entity)
        {
            interactionFlow ??= EntityInteractionFlow.Create(this);
            interactionFlow.Execute(entity);
        }

        private class EntityInteractionFlow
        {
            protected readonly OfficialMainlineMapRuntime Host;

            protected EntityInteractionFlow(OfficialMainlineMapRuntime host) => Host = host;

            public static EntityInteractionFlow Create(OfficialMainlineMapRuntime host) => host.mapClassId switch
            {
                10 => new OpeningIslandInteraction(host),
                12 => new MountainInteraction(host),
                14 => new DragonInteraction(host),
                _ => new EntityInteractionFlow(host)
            };

            public void Execute(Map10RuntimeEntity entity)
            {
                if (TryBeforeCommonInteraction(entity)) return;
                if (Host.puzzleModule.TryPush(entity)) return;
                if (Host.exploration.InteractExploreEntity(entity)) return;
                if (OfficialMainlineStaminaModule.IsStaminaPoint(entity))
                {
                    if (entity.EntityClassId == 5011)
                    {
                        if (Host.stamina.StaminaCanStart(entity)) Host.ShowStageDialog(entity, null);
                    }
                    else Host.stamina.CollectStaminaPoint(entity);
                    return;
                }
                if (entity.TypeId == 223)
                {
                    Host.statues.InteractHero(entity);
                    return;
                }
                if (Host.localSave.completedEntityPlacements.Contains(entity.PlacementId)) return;
                if (Host.MapProfile.HasNativeUi && entity.EntityClassId == 6620)
                {
                    Host.statues.InteractWitch(entity);
                    return;
                }
                if (Host.MapProfile.HasNativeUi && entity.TypeId == 202)
                {
                    Host.statues.ShowGoddessDialog(entity);
                    return;
                }
                if (Host.IsEntityLocked(entity))
                {
                    Host.hud.ShowOfficialNotice("前方有魔物阻挡");
                    return;
                }
                if (TryAfterLockCheck(entity)) return;
                if (Host.puzzleModule.TryUseStageSwitch(entity)) return;
                if (TryAfterStageSwitch(entity)) return;
                if (entity.TypeId == 503)
                {
                    Host.CompleteEntity(entity);
                    Host.hud.ShowOfficialNotice("已探索");
                    return;
                }
                if (entity.AwardItems.Length > 0)
                {
                    Host.CollectEntityAwards(entity);
                    return;
                }
                int scenario = entity.EntityClassId == 6501 || entity.EntityClassId == 6502
                    ? (entity.State == 0 ? 1 : 6)
                    : entity.TypeId == 4 ? 1 : entity.TypeId == 103 ? 6 : 0;
                Map10RuntimeMapTalkEntry talk = scenario > 0 ? Host.ResolveMapTalk(entity, scenario) : null;
                if (talk != null && !string.IsNullOrEmpty(talk.TalkId))
                {
                    Host.StartStoryGraph(talk.TalkId, entity, () =>
                    {
                        if (entity.StageIds.Any(value => value > 0)) Host.ShowStageDialog(entity, null);
                    });
                    return;
                }
                if (talk != null && talk.DialogId > 0)
                {
                    Host.PlayMapTalkDialog(talk, entity);
                    return;
                }
                int stageId = Host.ResolveEntityStageId(entity);
                if (stageId <= 0)
                {
                    Host.hud.ShowOfficialNotice("该实体暂无可执行的本地交互");
                    return;
                }
                if (stageId == 1001 && !Host.HasStory("FirstBattle"))
                {
                    if (!Host.localSave.firstBattleIntroShown)
                    {
                        Host.StartFirstBattleIntroduction();
                        return;
                    }
                    Host.ShowStageDialog(entity, () => Host.PlayStory("FirstBattle", 2, () =>
                        {
                            Host.CompleteStory("FirstBattle");
                            Host.SaveLocalProgress();
                        }));
                    return;
                }
                Host.ShowStageDialog(entity, null);
            }

            protected virtual bool TryBeforeCommonInteraction(Map10RuntimeEntity entity) => false;
            protected virtual bool TryAfterLockCheck(Map10RuntimeEntity entity) => false;
            protected virtual bool TryAfterStageSwitch(Map10RuntimeEntity entity) => false;
        }

        private sealed class OpeningIslandInteraction : EntityInteractionFlow
        {
            public OpeningIslandInteraction(OfficialMainlineMapRuntime host) : base(host) { }

            protected override bool TryAfterStageSwitch(Map10RuntimeEntity entity)
            {
                if (entity.PlacementId != 216 || Host.HasStory("FirstMeetChaos")) return false;
                if (Host.chaosNpc != null) Host.entityView.RemoveStoryEntity(Host.chaosNpc);
                MapGridPoint npcGrid = Host.navigation.FindAdjacentStoryGrid();
                Host.chaosNpc = Host.entityView.SpawnStoryEntity(8402,
                    "Map/Common/EntityDisplaysWorldNPC/WorldNPC_Common/8402_view",
                    new Vector2(npcGrid.X, npcGrid.Y));
                Host.PlayStory("FirstMeetChaos", 0, () => Host.ShowStageDialog(entity, () =>
                {
                    Host.entityView.RemoveStoryEntity(Host.chaosNpc);
                    Host.chaosNpc = null;
                    Host.CompleteStory("FirstMeetChaos");
                    Host.SaveLocalProgress();
                }));
                return true;
            }
        }

        private sealed class MountainInteraction : EntityInteractionFlow
        {
            public MountainInteraction(OfficialMainlineMapRuntime host) : base(host) { }

            protected override bool TryAfterLockCheck(Map10RuntimeEntity entity)
            {
                if (Host.IsMap12StelePresentation(entity))
                {
                    Host.ShowMap12SteleDialog(entity);
                    return true;
                }
                return Host.TryCollectMap12Chest(entity) || Host.TryMap12BuildingInteraction(entity);
            }
        }

        private sealed class DragonInteraction : EntityInteractionFlow
        {
            public DragonInteraction(OfficialMainlineMapRuntime host) : base(host) { }

            protected override bool TryBeforeCommonInteraction(Map10RuntimeEntity entity)
            {
                if (Host.TryInteractRoadblock(entity)) return true;
                if (entity.PlacementId != 103) return false;
                Host.ShowMap15PreparationDialog();
                return true;
            }
        }

        private void CompleteEntity(Map10RuntimeEntity entity)
        {
            if (!localSave.completedEntityPlacements.Contains(entity.PlacementId))
            {
                localSave.completedEntityPlacements = localSave.completedEntityPlacements
                    .Concat(new[] { entity.PlacementId }).ToArray();
                ProgressionResult recorded = progressionSave.RecordEntityTagCompleted(MapReceiptPrefix + "entity:" + entity.PlacementId,
                    MapReceiptPrefix + slotId + ":entity:" + entity.PlacementId);
                if (recorded.Status == ProgressionResultStatus.InvalidState)
                    throw new InvalidOperationException(recorded.Message);
            }
            regions.RefreshRegionProgress();
            RefreshEntityActivity();
            SaveLocalProgress();
        }

        private void CollectEntityAwards(Map10RuntimeEntity entity)
        {
            foreach (Map10RuntimeAwardItem award in entity.AwardItems)
            {
                string receipt = MapReceiptPrefix + slotId + ":entity:" + entity.PlacementId + ":item:" + award.ItemId;
                ProgressionResult result = progressionSave.ApplyInventoryTransaction(receipt, save =>
                {
                    InventoryOperationResult granted = OfflineInventoryOperations.Grant(save.Player,
                        award.ItemId, award.Count, DateTimeOffset.UtcNow.ToUnixTimeSeconds());
                    if (!granted.IsApplied)
                        throw new InvalidOperationException("Official Map10 item award could not be applied: " + award.ItemId);
                });
                if (result.Status == ProgressionResultStatus.InvalidState)
                    throw new InvalidOperationException(result.Message);
            }

            CompleteEntity(entity);
            Map10RuntimeAwardItem first = entity.AwardItems[0];
            hud.ShowOfficialNotice("获得物品 " + first.ItemId + " ×" + first.Count);
        }

        private bool IsEntityLocked(Map10RuntimeEntity entity)
        {
            if (!regions.IsRegionAccessible(entity.Region)) return true;
            if (puzzleModule.Contains(entity.PlacementId) && entity.LockType > 1)
                return !puzzleModule.RulesSession.IsUnlocked(entity.PlacementId);
            if (entity.LockType <= 0 || entity.LockedByEntityGroups.Length == 0) return false;
            return entity.LockedByEntityGroups.Any(groupId => !IsEntityGroupComplete(groupId));
        }

        private bool IsEntityGroupComplete(int groupId) =>
            MainlineMapEntityRestore.IsEntityGroupComplete(groupId, localSave, mapEntities);

        private void ValidateEntityLockGroups()
        {
            foreach (Map10RuntimeEntity entity in mapEntities.Values)
                foreach (int groupId in entity.LockedByEntityGroups)
                    if (!mapEntities.ContainsKey(groupId))
                        throw new InvalidDataException("Official Map10 lock references a missing entity group: " + groupId);
        }

        private void RefreshEntityActivity()
        {
            if (entityView == null || localSave == null) return;
            SynchronizeMap12ClaimedChests();
            SynchronizeMap12BuildingCompletions();
            var presentation = CreateEntityPresentation();
            foreach (Map10RuntimeEntity entity in mapEntities.Values)
            {
                MainlineMapEntityPresentation.Result result = ReadLiveEntityPresentation(presentation, entity, out var waterState);
                if (waterState != null)
                {
                    if (!entity.Grid.Equals(waterState.Grid))
                        mapGridVisibility?.SetEntityPosition(entity.PlacementId,
                            new Zjcs.Official.World.NativeTerrain.Common.Pos2d(waterState.Grid.X, waterState.Grid.Y));
                    entity.Grid = waterState.Grid;
                    entity.Active = waterState.Spawned;
                    entityView.SetEntityGrid(entity.PlacementId, waterState.Grid);
                }
                miniMap.SetEntityPresentation(entity.PlacementId, result);
                entityView.SetEntityState(entity.PlacementId, result.State);
                bool active = result.Active;
                if (mapClassId == 13 && localSave.completedEntityPlacements.Contains(entity.PlacementId)
                    && map13Trees != null && map13Trees.KeepRemovalActive(entity.PlacementId)) active = true;
                entityView.SetEntityActive(entity.PlacementId, active);
            }
            puzzleModule?.SynchronizeGround();
            map12SteleEntities?.Refresh();
            // Remember newly enabled entities before a later interaction removes them.
            if (mapGridVisibility != null)
                _ = mapGridVisibility.ExploredEntityIds;
            if (MapProfile.HasNativeUi) miniMap.RefreshNativeMiniMapMarks();
        }

        private MainlineMapEntityPresentation CreateEntityPresentation() =>
            new MainlineMapEntityPresentation(session.Definition, MapProfile, localSave,
                progressionSave.Save, mapLogicTags, regions.IsRegionAccessible, DateTimeOffset.UtcNow.ToUnixTimeSeconds());

        private MainlineMapEntityPresentation.Result ReadLiveEntityPresentation(
            MainlineMapEntityPresentation presentation, Map10RuntimeEntity entity, out Map13WaterState waterState)
        {
            waterState = puzzleModule?.WaterState(entity.PlacementId);
            int state = waterState?.State ?? entity.State;
            bool spawned = waterState?.Spawned ?? puzzleModule?.IsSpawned(entity) ?? entity.Active;
            return presentation.Read(entity, state, spawned);
        }

        private bool IsMapLogicEntityDestroyed(int placementId)
        {
            return MainlineMapEntityPresentation.IsDestroyed(placementId, mapLogicTags, localSave, progressionSave.Save);
        }

        private void ApplyStoryMapLogicStates(Map10RuntimeMapLogicState[] states)
        {
            foreach (Map10RuntimeMapLogicState state in states ?? Array.Empty<Map10RuntimeMapLogicState>())
            {
                if (state == null || string.IsNullOrWhiteSpace(state.Tag))
                    throw new InvalidDataException("Official Map10 story map-logic state is malformed.");
                Map10RuntimeLogicTag logicTag = mapLogicTags.Values.FirstOrDefault(value => value.Tag == state.Tag);
                bool virtualMap13Tag = mapClassId == 13 && logicTag == null;
                if (!virtualMap13Tag && (logicTag == null || !mapEntities.ContainsKey(logicTag.LogicId)))
                    throw new InvalidDataException("Official Map10 story map-logic tag is not in the loaded map: " + state.Tag);
                if (state.State < 0)
                {
                    ProgressionResult result = progressionSave.RecordEntityTagCompleted(state.Tag,
                        MapReceiptPrefix + slotId + ":logic-tag:" + state.Tag);
                    if (result.Status == ProgressionResultStatus.InvalidState)
                        throw new InvalidOperationException(result.Message);
                }
                Map10RuntimeMapLogicState saved = localSave.mapLogicStates.FirstOrDefault(value =>
                    value != null && value.Tag == state.Tag);
                if (saved == null)
                    localSave.mapLogicStates = localSave.mapLogicStates.Concat(new[]
                    {
                        new Map10RuntimeMapLogicState { Tag = state.Tag, State = state.State }
                    }).ToArray();
                else saved.State = state.State;
            }
            RefreshEntityActivity();
            SaveLocalProgress();
        }

        internal sealed class Map10RuntimeEntity
        {
            public int PlacementId;
            public int State;
            public int EntityClassId;
            public int TypeId;
            public string TalkTag;
            public string ModelPath;
            public int Region;
            public MapGridPoint Grid;
            public int[] StageIds;
            public Map10RuntimeEntityStageBinding[] StageBindings;
            public int[] PeriodicityGroupIds;
            public int[] PlayerPeriodicityGroupIds;
            public bool Active;
            public int LockType;
            public int[] LockedByEntityGroups;
            public int[] LockConditionEntityIds;
            public string LockParamsJson;
            public bool ConditionEntityNeverDestroy;
            public bool ConditionEntityInactiveInUnlock;
            public Map10RuntimeAwardItem[] AwardItems;
            public int ChangeMapClassId;

            public Map10RuntimeEntity(OfficialMap10EntityInfo info)
            {
                PlacementId = info.PlacementId;
                State = info.State;
                EntityClassId = info.EntityClassId;
                TypeId = info.TypeId;
                ModelPath = info.ModelPath;
                Region = info.Region;
                Grid = new MapGridPoint(info.Grid[0], info.Grid[1]);
                StageIds = info.StageIds ?? Array.Empty<int>();
                StageBindings = info.StageBindings ?? Array.Empty<Map10RuntimeEntityStageBinding>();
                PeriodicityGroupIds = info.PeriodicityGroupIds ?? Array.Empty<int>();
                PlayerPeriodicityGroupIds = info.PlayerPeriodicityGroupIds ?? Array.Empty<int>();
                Active = info.Active;
                LockType = info.LockType;
                LockedByEntityGroups = info.LockedByEntityGroups ?? Array.Empty<int>();
                LockConditionEntityIds = info.LockConditionEntityIds;
                LockParamsJson = info.LockParamsJson;
                ConditionEntityNeverDestroy = info.ConditionEntityNeverDestroy;
                ConditionEntityInactiveInUnlock = info.ConditionEntityInactiveInUnlock;
                AwardItems = info.AwardItems ?? Array.Empty<Map10RuntimeAwardItem>();
                ChangeMapClassId = info.ChangeMapClassId;
            }

            internal Map10RuntimeEntity(int placementId, MapGridPoint grid)
            {
                PlacementId = placementId;
                EntityClassId = 3001;
                Grid = grid;
                Active = true;
                StageIds = Array.Empty<int>();
                StageBindings = Array.Empty<Map10RuntimeEntityStageBinding>();
                PeriodicityGroupIds = Array.Empty<int>();
                PlayerPeriodicityGroupIds = Array.Empty<int>();
                LockedByEntityGroups = Array.Empty<int>();
                LockConditionEntityIds = Array.Empty<int>();
                AwardItems = Array.Empty<Map10RuntimeAwardItem>();
            }
        }
    }
}
