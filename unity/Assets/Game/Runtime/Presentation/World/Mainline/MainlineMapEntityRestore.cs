using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.Progression;
using Zjcs.Offline.World;
using Zjcs.Official.World;
using Zjcs.Presentation.OfflineWorld;
using Entity = Zjcs.Presentation.World.OfficialMainlineMapRuntime.Map10RuntimeEntity;

namespace Zjcs.Presentation.World
{
    internal static class MainlineMapEntityRestore
    {
        internal const string MountLiftCompletionTag = "map12:building:3501";

        internal static TextAsset LoadEntityCatalog(OfficialMainlineMapProfile profile)
        {
            var asset = Resources.Load<TextAsset>(profile.EntityCatalogResource);
            if (asset == null)
                throw new InvalidDataException($"Official Map{profile.MapClassId} entity data is missing.");
            return asset;
        }

        internal static OfficialMap10EntityView.EntityRecord ExploreRecord(OfficialWorldExplorationCatalog catalog,
            OfflineExploreEntity entity)
        {
            var template = catalog.Data.entities.Single(value => value.entityClassId == entity.EntityClassId);
            return new OfficialMap10EntityView.EntityRecord
            {
                placementId = entity.PlacementId, entityClassId = entity.EntityClassId,
                typeId = template.parameters.WorldStageType, grid = new[] { entity.X, entity.Y },
                region = entity.Region, area = entity.Area, state = entity.State, active = true
            };
        }

        internal static Dictionary<int, int> RegionPoints(OfficialMapDefinition definition, Map10LocalSave local,
            IEnumerable<Entity> entities, IReadOnlyDictionary<int, Map10RuntimeLogicTag> tags)
        {
            var completed = new HashSet<int>(local.completedEntityPlacements);
            var states = local.puzzleStates.ToDictionary(value => value.PlacementId, value => value.State);
            foreach (Entity entity in entities) states[entity.PlacementId] = entity.State;
            foreach (var state in local.mapLogicStates)
                foreach (var tag in tags.Values.Where(value => value.Tag == state.Tag)) states[tag.LogicId] = state.State;
            return OfficialMapProgressAdapter.CalculateRegionPoints(definition, states, completed);
        }

        internal static MapPuzzleRule[] ReadPuzzleRules(int mapClassId, Map10RuntimeStoryData story) =>
            mapClassId == 14 ? Map14PuzzleAssets.LoadDefault().Load().Rules
                // The island has no puzzle terminals or push/overlap entities;
                // its story catalog therefore omits this optional collection.
                : mapClassId == 10 ? story?.puzzleRules ?? Array.Empty<MapPuzzleRule>() : story?.puzzleRules;

        internal static OfflineMapPuzzleSession OpenPuzzles(MapPuzzleRule[] rules, MapPuzzleEntityState[] saved,
            IReadOnlyDictionary<int, Entity> entities, Func<Map10LocalSave> local)
        {
            var session = new OfflineMapPuzzleSession(rules, saved,
                id => entities.TryGetValue(id, out var entity) ? entity.State : 0,
                id => IsEntityGroupComplete(id, local(), entities));
            session.RefreshLocks();
            return session;
        }

        internal static bool RestorePuzzleEntities(OfflineMapPuzzleSession puzzles, ISet<int> puzzleIds,
            IReadOnlyDictionary<int, Entity> entities, bool restorePositions, Action<Entity, MapGridPoint> restorePosition = null)
        {
            bool changed = false;
            foreach (MapPuzzleRule rule in puzzles.Rules)
            {
                if (!puzzleIds.Contains(rule.PlacementId)) continue;
                Entity entity = entities[rule.PlacementId];
                int state = puzzles.State(rule.PlacementId);
                changed |= entity.State != state;
                entity.State = state;
                if (restorePositions)
                {
                    MapGridPoint position = puzzles.Position(rule.PlacementId);
                    if (restorePosition == null) entity.Grid = position;
                    else restorePosition(entity, position);
                }
            }
            return changed;
        }

        internal static bool IsEntityGroupComplete(int id, Map10LocalSave local, IReadOnlyDictionary<int, Entity> entities) =>
            entities.TryGetValue(id, out var entity) && (local.completedEntityPlacements.Contains(id)
                || entity.StageIds.Any(local.completedStages.Contains));

        internal static HashSet<int> SelectPuzzles(int mapClassId, MapPuzzleRule[] puzzleRules, ISet<int> entities)
        {
            if (puzzleRules == null || (mapClassId == 11 && puzzleRules.Count(value => value.TerminalLockIds.Length > 0) != 7)
                || ((mapClassId == 12 || mapClassId == 13) && puzzleRules.Count(value => value.TerminalPuzzleType > 0) != 11))
                throw new InvalidDataException("Map" + mapClassId + " official puzzle bindings are incomplete.");
            var puzzleEntityIds = new HashSet<int>(puzzleRules.Where(value => value.TerminalPuzzleType > 0
                || value.HasPushResult || value.HasOverlapDetector || value.LockType > 1
                || value.EntityClassId == 6503).Select(value => value.PlacementId));
            if (mapClassId == 11) puzzleEntityIds.UnionWith(puzzleRules.Select(value => value.PlacementId));
            if (mapClassId == 12) puzzleEntityIds.UnionWith(new[] { 503, 3501 });
            bool added;
            do
            {
                added = false;
                foreach (MapPuzzleRule rule in puzzleRules.Where(value => puzzleEntityIds.Contains(value.PlacementId)).ToArray())
                    foreach (int id in rule.TerminalLockIds.Concat(rule.TerminalRemoveIds).Concat(rule.TerminalBoxIds)
                        .Concat(rule.PushBoxDetectorIds).Concat(rule.PushBoxIds).Concat(rule.SpawnIds)
                        .Concat(rule.LockConditions.Select(value => value.PlacementId))
                        .Concat(rule.Notify.SelectMany(value => value.Infos).Select(value => value.LoEntId))
                        .Concat(rule.OtherStates.SelectMany(value => value.StageDatas).Select(value => value.LoEntId)))
                        if (entities.Contains(id)) added |= puzzleEntityIds.Add(id);
            } while (added);
            return puzzleEntityIds;
        }

        internal static void RecoverGatherables(int map, OfficialMapGatheringCatalog catalog, Map10LocalSave localSave, OfflineMainlineSave profile)
        {
            localSave.completedEntityPlacements = localSave.completedEntityPlacements.Concat(catalog.Data.sites
                .Where(v => v.MapClassId == map && v.RefreshInterval == 0 && profile.World.CompletedEntityTags.Contains(
                    OfficialMapGatheringCatalog.CompletionTag(map, v.PlacementId)))
                .Select(v => v.PlacementId)).Distinct().ToArray();
        }

        internal static void RestoreGatherable(Entity entity, OfficialMapGatheringCatalog catalog, int map, OfflineMainlineSave profile)
        {
            var state = profile.World.MapInteractions.SingleOrDefault(v => v.MapClassId == map && v.PlacementId == entity.PlacementId);
            if (state == null || state.EntityClassId == 0) return;
            var site = catalog.Find(map, entity.PlacementId);
            if (site == null || site.RefreshInterval <= 0 || state.EntityClassId != site.EntityClassId
                && !catalog.Group(site.RefreshGroup).EntityIds.Contains(state.EntityClassId))
                throw new InvalidDataException("Saved gathering variant is outside its official refresh group.");
            var template = catalog.Template(map, state.EntityClassId);
            entity.EntityClassId = template.EntityClassId;
            entity.TypeId = template.TypeId;
            entity.ModelPath = template.ModelPath;
            entity.Grid = new MapGridPoint(state.GridX, state.GridY);
        }

        internal static void RecoverChests(OfficialMap12ChestCatalog map12Chests, Map10LocalSave localSave, OfflineMainlineSave profile)
        {
            localSave.completedEntityPlacements = localSave.completedEntityPlacements.Concat(map12Chests.Data.chests
                .Where(v => profile.World.CompletedEntityTags.Contains(OfficialMap12ChestCatalog.CompletionTag(v.PlacementId)))
                .Select(v => v.PlacementId)).Distinct().ToArray();
        }

        internal static void RecoverSteles(OfficialMap12SteleCatalog map12Steles, Map10LocalSave localSave, OfflineMainlineSave profile)
        {
            foreach (var source in map12Steles.Data.Steles.Where(v => profile.World.CompletedEntityTags
                .Contains(OfficialMap12SteleCatalog.CompletionTag(v.PlacementId))))
            {
                // A profile award commit may precede the separate map-file
                // write. Restore once-only eligibility from the profile first.
                if (!localSave.completedStages.Contains(source.StageId))
                    localSave.completedStages = localSave.completedStages.Concat(new[] { source.StageId }).ToArray();
                if (!localSave.completedPeriodicityGroups.Contains(source.PeriodicityGroupId))
                    localSave.completedPeriodicityGroups = localSave.completedPeriodicityGroups.Concat(new[] { source.PeriodicityGroupId }).ToArray();
                if (!localSave.completedEntityPlacements.Contains(source.PlacementId))
                    localSave.completedEntityPlacements = localSave.completedEntityPlacements.Concat(new[] { source.PlacementId }).ToArray();
            }
        }

        internal static void SynchronizeChests(OfficialMap12ChestCatalog map12Chests, Map10LocalSave localSave,
            IDictionary<int, Entity> mapEntities, OfflineMapPuzzleSession puzzles)
        {
            foreach (var chest in map12Chests.Data.chests.Where(v => localSave.completedEntityPlacements.Contains(v.PlacementId)))
            {
                if (!mapEntities.TryGetValue(chest.PlacementId, out var entity)) continue;
                entity.State = chest.CompleteState;
                // Native AutoNextState + DestroyOnEnd also releases occupancy.
                // Keep claimed puzzle rewards absent through terminal resets.
                puzzles.SynchronizeExternalEntity(chest.PlacementId, chest.CompleteState, false, entity.Grid);
            }
        }

        internal static bool HasMountLiftCompletion(OfflineMainlineSave profile) =>
            profile.World.CompletedEntityTags.Contains(MountLiftCompletionTag);

        internal static void RestoreMountLift(IReadOnlyDictionary<int, Entity> entities, OfflineMapPuzzleSession puzzles)
        {
            const int liftPlacement = 3501;
            puzzles.SetState(liftPlacement, 1);
            entities[liftPlacement].State = 1;
        }

        internal static bool WitchNextState(Map11RuntimeWitchInfo info, Map10LocalSave local, int placement) =>
            info.IsNextState || local.battleResults.Any(value => value.placementId == placement && value.stageId == 20001 && value.won);

        internal static int WitchActivationIndex(OfflineMainlineSave profile, int mapClassId, int placement) =>
            profile.World.ActivatedWitches.FindIndex(value => value.MapClassId == mapClassId && value.PlacementId == placement);

        internal static void RestoreHero(Entity entity, Map10LocalSave local, OfflineMainlineSave profile, int mapClassId)
        {
            bool isPublic = MainlineMapEntityPresentation.IsPublic(profile, mapClassId, entity.Region);
            entity.State = MainlineMapEntityPresentation.HeroState(profile, mapClassId, entity.PlacementId, isPublic);
            if (MainlineMapEntityPresentation.HeroActivated(profile, mapClassId, entity.PlacementId)
                && !local.completedEntityPlacements.Contains(entity.PlacementId))
                local.completedEntityPlacements = local.completedEntityPlacements.Concat(new[] { entity.PlacementId }).ToArray();
        }
    }
}
