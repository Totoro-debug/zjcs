using System;
using Zjcs.Offline.Story;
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
        private const int StoryPlayerPlacementId = -1;
        [Serializable]
        private sealed class StoryMapActivationFields { public int MapClassId; }

        [Serializable]
        private sealed class StoryAloneWorldFields { public int MapAloneWorldClassId; }

        [Serializable]
        private sealed class StoryFollowerFields { public int[] NpcClassIds, FollowerClassId; }

        [Serializable]
        private sealed class StoryEnterRegionFields { public int MapClassId, RegionId, RegionStatus, OnlyCheckMove; }

        [Serializable]
        private sealed class StoryLeaveRegionFields { public int MapClassId, RegionId; }

        [Serializable]
        private sealed class StoryNearEntityFields
        {
            public int MapClassId, RegionId, Dist, IsUseClassId, EntClassId, EntStageType;
        }

        [Serializable]
        private sealed class StoryInteractionRangeFields
        {
            public string LoEntityTag;
            public int MapClassId, LoEntityId, IsRevert;
        }

        [Serializable]
        private sealed class StoryTriggerFields { public string Key; }

        [Serializable]
        private sealed class StoryGameResultFields
        {
            public int StageId;
            public int LeaveOnOutsideBattle;
            public int WaitGameDestroy, NeedMask;
        }

        [Serializable]
        private sealed class StoryCameraMoveFields
        {
            public Vector2 TargetPosition;
            public float Duration;
        }

        private readonly Dictionary<string, HashSet<string>> storyBlackboards =
            new Dictionary<string, HashSet<string>>(StringComparer.Ordinal);
        private readonly Dictionary<string, Dictionary<string, string>> storyProperties =
            new Dictionary<string, Dictionary<string, string>>(StringComparer.Ordinal);

        public static bool OfficialStoryEnteredMapRegion(int previousRegion, int currentRegion,
            int targetRegion, bool onlyCheckMove) => (targetRegion == -1 || currentRegion == targetRegion)
                && (!onlyCheckMove || previousRegion != targetRegion);

        public static bool OfficialStoryLeftMapRegion(int previousRegion, int currentRegion,
            int targetRegion) => (targetRegion == -1 || previousRegion == targetRegion)
                && currentRegion != previousRegion;

        public static bool OfficialStoryNearEntity(int playerX, int playerY, int entityX, int entityY,
            int distance) => distance > 0 && Math.Abs(playerX - entityX) + Math.Abs(playerY - entityY) <= distance;

        public static bool OfficialStoryTriggerSet(ISet<string> triggerKeys, string key)
        {
            if (triggerKeys == null || string.IsNullOrWhiteSpace(key))
                throw new ArgumentException("Official story triggers require a key set and key.");
            return triggerKeys.Add(key);
        }

        public static bool OfficialStoryTriggerIsSet(IEnumerable<string> triggerKeys, string key) =>
            !string.IsNullOrWhiteSpace(key) && triggerKeys != null && triggerKeys.Contains(key);

        private Map10RuntimeMapTalkEntry ResolveMapTalk(Map10RuntimeEntity entity, int scenario)
        {
            string entityId = "entity_" + entity.EntityClassId + "_name";
            bool stopTagFallback = false;
            Map10RuntimeMapTalkEntry match = FindMapTalk(entityId, scenario, entity.TalkTag, ref stopTagFallback);
            if (match != null || stopTagFallback || string.IsNullOrEmpty(entity.TalkTag)) return match;
            return FindMapTalk(entityId, scenario, string.Empty, ref stopTagFallback);
        }

        private bool TryPlayEntityTalk(Map10RuntimeEntity entity, int scenario, Action completed = null,
            bool offerStage = true)
        {
            var talk = ResolveMapTalk(entity, scenario);
            if (talk == null) return false;
            if (!string.IsNullOrEmpty(talk.TalkId))
            {
                Action afterStory = completed;
                if (afterStory == null && offerStage)
                    afterStory = () =>
                    {
                        if (entity.StageIds.Any(value => value > 0)) ShowStageDialog(entity, null);
                    };
                StartStoryGraph(talk.TalkId, entity, afterStory);
                return true;
            }
            if (talk.DialogId <= 0) return false;
            PlayMapTalkDialog(talk, entity, completed, offerStage);
            return true;
        }

        private Map10RuntimeMapTalkEntry FindMapTalk(string entityId, int scenario, string tag,
            ref bool stopTagFallback)
        {
            foreach (Map10RuntimeMapTalkEntry entry in mapTalkEntries)
            {
                if (entry == null || entry.EntityId != entityId || entry.Scenario != scenario
                    || (entry.Tag ?? string.Empty) != (tag ?? string.Empty))
                    continue;
                if (!IsMapTalkConditionMet(entry.Condition)) continue;
                bool hasStory = !string.IsNullOrEmpty(entry.TalkId);
                if (!hasStory && entry.DialogId <= 0) continue;
                if (hasStory && stories.TryGetValue(entry.TalkId, out Map10RuntimeStory story)
                    && story.maxCount > 0 && GetStoryPlayCount(entry.TalkId) >= story.maxCount)
                {
                    if (!string.IsNullOrEmpty(entry.Tag) && entry.FouceStopOnTagEqual)
                    {
                        stopTagFallback = true;
                        return null;
                    }
                    continue;
                }
                return entry;
            }
            return null;
        }

        private bool IsMapTalkConditionMet(Map10RuntimeTalkCondition condition)
        {
            if (condition == null || condition._type == "NoneCondition") return true;
            if (condition._type == "CompositeAndCondition")
                return condition.Ids != null && condition.Ids.Length > 0
                    && condition.Ids.All(id => mapTalkConditions.TryGetValue(id, out Map10RuntimeTalkCondition part)
                        && IsMapTalkConditionMet(part));
            if (condition._type == "CompositeOrCondition")
                return condition.Ids != null && condition.Ids.Any(id =>
                    mapTalkConditions.TryGetValue(id, out Map10RuntimeTalkCondition part)
                    && IsMapTalkConditionMet(part));
            if (condition._type == "StoryCountCondition")
                return Compare(GetStoryPlayCount(condition.StoryKey), condition.Op, condition.Count);
            if (condition._type == "StoryStatusCondition")
                return progressionSave != null && progressionSave.StoryStatus(condition.StoryKey) == condition.Status;
            if (condition._type == "MapWorldAloneStatusCondition")
                return progressionSave != null && Compare(
                    progressionSave.WorldAloneStatus(condition.MapClassId), condition.Op, condition.Status);
            if (condition._type == "StagePassCondition")
                return progressionSave.StageWinCount(condition.StageId) > 0
                    || localSave.completedStages.Contains(condition.StageId);
            if (condition._type == "MapLogicEntityEndByTagCondition")
                return progressionSave.Save.World.CompletedEntityTags.Contains(condition.Tag)
                    || localSave.mapLogicStates.Any(value => value != null && value.Tag == condition.Tag
                        && value.State < 0);
            if (condition._type == "PlayerProfessionCondition")
                return condition.Profession == 0;
            if (condition._type == "InitialWeaponCondition")
                return progressionSave != null && progressionSave.Save.Player.InitialWeaponType == condition.WeaponType;
            if (condition._type == "MaxProfessionRankCondition")
                return progressionSave != null && Compare(progressionSave.Save.Player.MaxProfessionRank,
                    condition.Op, condition.Rank);
            return false;
        }

        private void StartStoryGraph(string key, Map10RuntimeEntity context, Action completed)
        {
            if (storyRunning) throw new InvalidOperationException("A Map10 story is already running.");
            if (!stories.TryGetValue(key, out activeStory))
                throw new InvalidDataException("Official Map10 story is missing: " + key);
            storyBlackboards.Clear();
            storyProperties.Clear();
            activeStoryRootKey = key;
            storyRunning = true;
            storyContextEntity = context;
            storyFinished = completed;
            SetStoryStatus(key, 1);
            storyEntities.Clear();
            storyEntityClasses.Clear();
            RegisterStoryProperties(activeStory);
            if (key == "SavingChick" && context != null && context.EntityClassId == 8417)
            {
                storyHiddenContextEntity = mapEntityObject(context.PlacementId);
                if (storyHiddenContextEntity != null) storyHiddenContextEntity.SetActive(false);
            }
            storyModule ??= new StoryModule<Map10RuntimeStory, Map10RuntimeStoryNode>(
                graph => graph.entryNodeId, FindStoryNode, ExecuteStoryNode);
            Map10RuntimeStory root = activeStory;
            try
            {
                storyModule.Play(root, () =>
                {
                    CompleteStory(root.key);
                    IncrementStoryPlayCount(root.key);
                    SaveLocalProgress();
                    FinishStoryGraph();
                });
            }
            catch (Exception error) { HandleStoryError(error); }
        }

        private void RegisterStoryProperties(Map10RuntimeStory story)
        {
            var values = new Dictionary<string, string>(StringComparer.Ordinal);
            foreach (Map10RuntimeStoryNode node in story.nodes ?? Array.Empty<Map10RuntimeStoryNode>())
            {
                if (node == null || node.type != "RegisterStoryPropertyNode") continue;
                StoryPropertyFields fields = JsonUtility.FromJson<StoryPropertyFields>(node.sourceJson);
                foreach (StoryPropertyReference reference in fields?.references?.RefIds ?? Array.Empty<StoryPropertyReference>())
                    if (reference?.data != null && !string.IsNullOrEmpty(reference.data.Name))
                        values[reference.data.Name] = reference.data.Value ?? string.Empty;
            }
            storyProperties[story.key] = values;
        }

        private StoryModule<Map10RuntimeStory, Map10RuntimeStoryNode> storyModule;
        private Action<int> storyResume;

        private void StartStoryWait(IEnumerator wait) => StartCoroutine(GuardStoryWait(wait, storyResume, false));
        private void StartNativeDialogWait(IEnumerator wait) => StartCoroutine(GuardStoryWait(wait, nativeDialogResume, true));

        private IEnumerator GuardStoryWait(IEnumerator wait, Action<int> continuation, bool native)
        {
            try
            {
                while (ReferenceEquals(continuation, native ? nativeDialogResume : storyResume))
                {
                    bool pending;
                    try { pending = wait.MoveNext(); }
                    catch (Exception error) { HandleStoryError(error); yield break; }
                    if (!pending) yield break;
                    yield return wait.Current;
                }
            }
            finally { (wait as IDisposable)?.Dispose(); }
        }

        private void RunStoryGraph(int nodeId)
        {
            try { storyResume?.Invoke(nodeId); }
            catch (Exception error) { HandleStoryError(error); }
        }

        private void HandleStoryError(Exception error)
        {
            Debug.LogException(error, this);
            AbortStoryGraph();
            hud.ShowOfficialNotice("剧情暂时无法继续");
        }

        private bool HasStoryInteractionRangeOverride(Map10RuntimeEntity entity, MapGridPoint point)
        {
            return entity != null && localSave?.interactionRangeOverrides != null
                && localSave.interactionRangeOverrides.Any(value => value != null
                    && value.mapClassId == mapClassId && value.logicId == entity.PlacementId
                    && value.x == point.X && value.y == point.Y);
        }

        private void ApplyStoryInteractionRangeOverride(Map10RuntimeStoryNode node)
        {
            StoryInteractionRangeFields fields = JsonUtility.FromJson<StoryInteractionRangeFields>(node.sourceJson);
            if (mapClassId != 13 || fields == null || fields.MapClassId != mapClassId
                || fields.LoEntityId <= 0 || string.IsNullOrWhiteSpace(fields.LoEntityTag))
                throw new InvalidDataException("Unsupported official interaction-range override in Map" + mapClassId + ".");
            int logicId = mapLogicTags.Values.FirstOrDefault(value => value.MapClass == mapClassId
                && value.Tag == fields.LoEntityTag)?.LogicId ?? fields.LoEntityId;
            if (logicId <= 0) throw new InvalidDataException("Official interaction-range override target is missing.");
            localSave.interactionRangeOverrides ??= Array.Empty<Map10RuntimeInteractionRangeOverride>();
            if (fields.IsRevert != 0)
            {
                localSave.interactionRangeOverrides = localSave.interactionRangeOverrides
                    .Where(value => value == null || value.logicId != logicId).ToArray();
            }
            else
            {
                MapGridPoint point = navigation.currentGrid;
                if (!localSave.interactionRangeOverrides.Any(value => value != null && value.logicId == logicId
                    && value.x == point.X && value.y == point.Y))
                    localSave.interactionRangeOverrides = localSave.interactionRangeOverrides
                        .Concat(new[] { new Map10RuntimeInteractionRangeOverride
                        { mapClassId = mapClassId, logicId = logicId, x = point.X, y = point.Y } }).ToArray();
            }
            SaveLocalProgress();
        }

        private IEnumerator ContinueStoryAfterDelay(float seconds, int nextNodeId)
        {
            Action<int> resume = storyResume;
            if (seconds > 0f) yield return new WaitForSecondsRealtime(seconds);
            if (storyRunning) resume(nextNodeId);
        }

        private IEnumerator ContinueStoryAfterNavigation(int nextNodeId)
        {
            Action<int> resume = storyResume;
            while (navigation.IsMoving && storyRunning) yield return null;
            if (storyRunning) resume(nextNodeId);
        }

        private void StartStoryGameResult(Map10RuntimeStoryNode node)
        {
            StoryGameResultFields fields = JsonUtility.FromJson<StoryGameResultFields>(node.sourceJson);
            StartStoryWait(ObserveStoryBattleResult(node, fields ?? new StoryGameResultFields()));
        }

        private StoryBattleResultWait storyBattleResultWait;

        private IEnumerator ObserveStoryBattleResult(Map10RuntimeStoryNode node, StoryGameResultFields fields)
        {
            Action<int> resume = storyResume;
            var wait = new StoryBattleResultWait(fields.StageId, fields.LeaveOnOutsideBattle != 0,
                battleController != null);
            bool immediateLeave = wait.Port != null;
            storyBattleResultWait = wait;
            if (fields.NeedMask != 0) StoryUi.ShowFullMask();
            try
            {
                while (wait.Port == null)
                {
                    yield return null;
                }
                if (!immediateLeave && fields.WaitGameDestroy != 0)
                {
                    while (battleController != null) yield return null;
                    StoryUi.ShowFullMask();
                    float until = Time.time + .1f;
                    while (Time.time < until) yield return null;
                }
            }
            finally
            {
                if (ReferenceEquals(storyBattleResultWait, wait)) storyBattleResultWait = null;
                if (fields.NeedMask != 0 || fields.WaitGameDestroy != 0) storyUi?.HideFullMask();
            }
            int next = StoryNext(node, wait.Port);
            resume(next != 0 ? next : StoryNext(node, "Exit"));
        }

        private IEnumerator ContinueStoryWhenBooleanCondition(Map10RuntimeStory story,
            Map10RuntimeStoryNode node, int nextNodeId)
        {
            Action<int> resume = storyResume;
            while (storyRunning && !EvaluateStoryBoolean(story, node)) yield return null;
            if (storyRunning) resume(nextNodeId);
        }

        private IEnumerator ContinueStoryWhenPlayerArrives(MapGridPoint target, int distance, int nextNodeId)
        {
            Action<int> resume = storyResume;
            storyWaitingForArrival = true;
            try
            {
                while (storyRunning && OfficialStoryManhattanDistance(navigation.currentGrid, target) > distance)
                    yield return null;
                storyWaitingForArrival = false;
                if (storyRunning) resume(nextNodeId);
            }
            finally { storyWaitingForArrival = false; }
        }

        private IEnumerator ContinueStoryWhenEnteringRegion(StoryEnterRegionFields condition, int nextNodeId)
        {
            Action<int> resume = storyResume;
            storyWaitingForArrival = true;
            try
            {
                MapGridPoint previous = navigation.currentGrid;
                int previousRegion = QueryMap13StoryRegion(previous);
                if (condition.OnlyCheckMove == 0 && (condition.RegionId == -1 || previousRegion == condition.RegionId))
                {
                    if (storyRunning) resume(nextNodeId);
                    yield break;
                }

                while (storyRunning)
                {
                    MapGridPoint current = navigation.currentGrid;
                    if (!current.Equals(previous))
                    {
                        int currentRegion = QueryMap13StoryRegion(current);
                        if (OfficialStoryEnteredMapRegion(previousRegion, currentRegion, condition.RegionId,
                                condition.OnlyCheckMove != 0)) break;
                        previous = current;
                        previousRegion = currentRegion;
                    }
                    yield return null;
                }
                storyWaitingForArrival = false;
                if (storyRunning) resume(nextNodeId);
            }
            finally { storyWaitingForArrival = false; }
        }

        private IEnumerator ContinueStoryWhenLeavingRegion(StoryLeaveRegionFields condition, int nextNodeId)
        {
            Action<int> resume = storyResume;
            storyWaitingForArrival = true;
            try
            {
                MapGridPoint previous = navigation.currentGrid;
                int previousRegion = QueryMap13StoryRegion(previous);
                while (storyRunning)
                {
                    MapGridPoint current = navigation.currentGrid;
                    if (!current.Equals(previous))
                    {
                        int currentRegion = QueryMap13StoryRegion(current);
                        if (OfficialStoryLeftMapRegion(previousRegion, currentRegion, condition.RegionId)) break;
                        previous = current;
                        previousRegion = currentRegion;
                    }
                    yield return null;
                }
                storyWaitingForArrival = false;
                if (storyRunning) resume(nextNodeId);
            }
            finally { storyWaitingForArrival = false; }
        }

        private IEnumerator ContinueStoryWhenNearEntity(StoryNearEntityFields condition, int nextNodeId)
        {
            Action<int> resume = storyResume;
            storyWaitingForArrival = true;
            try
            {
                while (storyRunning && !mapEntities.Values.Any(entity => entity.Active
                    && entity.EntityClassId == condition.EntClassId
                    && !localSave.completedEntityPlacements.Contains(entity.PlacementId)
                    && !IsMapLogicEntityDestroyed(entity.PlacementId)
                    && OfficialStoryNearEntity(navigation.currentGrid.X, navigation.currentGrid.Y,
                        entity.Grid.X, entity.Grid.Y, condition.Dist)))
                    yield return null;
                storyWaitingForArrival = false;
                if (storyRunning) resume(nextNodeId);
            }
            finally { storyWaitingForArrival = false; }
        }

        private int QueryMap13StoryRegion(MapGridPoint position)
        {
            if (session == null || !OfficialMapNavigationView.TryGetCell(session.Definition.Navigation,
                    position.X, position.Y, out int area, out int ground)) return -1;
            foreach (KeyValuePair<int, OfficialMainlineRegionConfig> region in regions.regionConfigs)
                if (region.Value.Areas.Contains(area)) return region.Key;
            return -1;
        }

        private IEnumerator MoveStoryEntity(GameObject entity, int destinationX, int destinationY,
            float speed, int nextNodeId)
        {
            Action<int> resume = storyResume;
            if (entity == null || session == null)
            {
                AbortStoryGraph();
                yield break;
            }
            OfficialMapNavigationView.WorldToGrid(session.Definition.Navigation,
                new OfficialMapVector3 { X = entity.transform.position.x, Y = entity.transform.position.y },
                out int startX, out int startY);
            List<MapGridPoint> path = navigation.FindPath(new MapGridPoint(startX, startY),
                new MapGridPoint(destinationX, destinationY));
            if (path == null || path.Count == 0)
            {
                AbortStoryGraph();
                hud.ShowOfficialNotice("剧情移动路线不可用");
                yield break;
            }
            foreach (MapGridPoint point in path)
            {
                if (entity == null || !storyRunning) yield break;
                Vector3 target = navigation.GridToWorld(point);
                while (Vector2.Distance(entity.transform.position, target) > 0.025f)
                {
                    entity.transform.position = Vector3.MoveTowards(entity.transform.position, target,
                        speed * Time.deltaTime);
                    yield return null;
                }
            }
            if (storyRunning) resume(nextNodeId);
        }

        private IEnumerator MoveStoryMapEntity(Map10RuntimeEntity operate, Map10RuntimeEntity interact,
            float speed, int nextNodeId)
        {
            Action<int> resume = storyResume;
            GameObject actor = entityView.FindEntityObject(operate.PlacementId);
            if (actor == null || session == null)
                throw new InvalidDataException("Official story map entity move target is not loaded.");
            List<MapGridPoint> path = navigation.FindPath(operate.Grid, interact.Grid, preferDistance: 1);
            if (path == null || path.Count == 0)
            {
                if (storyRunning) resume(nextNodeId);
                yield break;
            }
            float movementSpeed = Mathf.Max(0.1f, speed);
            foreach (MapGridPoint point in path.Skip(1))
            {
                if (!storyRunning) yield break;
                Vector3 target = navigation.GridToWorld(point);
                while (Vector2.Distance(actor.transform.position, target) > 0.025f && storyRunning)
                {
                    actor.transform.position = Vector3.MoveTowards(actor.transform.position, target,
                        movementSpeed * Time.deltaTime);
                    yield return null;
                }
            }
            operate.Grid = interact.Grid;
            Interact(interact);
            if (storyRunning) resume(nextNodeId);
        }

        private void AddStoryEntity(Map10RuntimeStoryNode node, Vector2 grid)
        {
            string modelPath = node.entityClassId == 8402
                ? "Map/Common/EntityDisplaysWorldNPC/WorldNPC_Common/8402_view"
                : mapEntities.Values.FirstOrDefault(value => value.EntityClassId == node.entityClassId)?.ModelPath;
            if (string.IsNullOrWhiteSpace(modelPath) && node.entityClassId >= 8400 && node.entityClassId < 8500)
                modelPath = "Map/Common/EntityDisplaysWorldNPC/WorldNPC_Common/" + node.entityClassId + "_view";
            if (string.IsNullOrWhiteSpace(modelPath))
                throw new InvalidDataException("Official Map10 story NPC model is missing: " + node.entityClassId);
            GameObject entity = entityView.SpawnStoryEntity(node.entityClassId, modelPath, grid);
            storyEntities[node.id] = entity;
            storyEntityClasses[node.id] = node.entityClassId;
            if (activeStoryRootKey == "FirstBattle" && node.entityClassId == 8402) firstBattleNpc = entity;
        }

        private Vector2 ResolveStorySpawnPosition(Map10RuntimeStory story, Map10RuntimeStoryNode node)
        {
            int positionNodeId = StoryNext(node, "Pos");
            if (positionNodeId == 0) return new Vector2(node.positionX, node.positionY);
            object position = EvaluateStoryValue(story, FindStoryNode(story, positionNodeId));
            if (position is Zjcs.Offline.World.MapGridPoint grid) return new Vector2(grid.X, grid.Y);
            throw new InvalidDataException("Official story NPC position is not a converted map grid: " + node.id);
        }

        private IEnumerable<int> localSaveFollowerClassIds => progressionSave.Save.Player.NpcFollowerClassIds;

        private void SetNpcFollowers(IEnumerable<int> classIds)
        {
            ProgressionResult result = progressionSave.SetNpcFollowerClassIds(classIds);
            if (result.Status == ProgressionResultStatus.InvalidState)
                throw new InvalidDataException("NPC follower state could not be saved: " + result.Message);
            mapLifecycle.RefreshFollowers();
        }

        private void RefreshMap13FollowerObjects()
        {
            foreach (GameObject follower in map13FollowerObjects.Values)
                if (follower != null) Destroy(follower);
            map13FollowerObjects.Clear();
            if (avatar == null || entityRoot == null || progressionSave?.Save?.Player?.NpcFollowerClassIds == null) return;
            int index = 0;
            var playerSorting = avatar.GetComponent<UnityEngine.Rendering.SortingGroup>();
            foreach (int classId in progressionSave.Save.Player.NpcFollowerClassIds)
            {
                var follower = new GameObject("Map13Follower_" + classId);
                follower.transform.SetParent(entityRoot, false);
                var sorting = follower.AddComponent<UnityEngine.Rendering.SortingGroup>();
                sorting.sortingLayerID = playerSorting == null ? SortingLayer.NameToID("Object") : playerSorting.sortingLayerID;
                sorting.sortingOrder = (playerSorting == null ? 0 : playerSorting.sortingOrder) + index + 1;
                follower.AddComponent<OfficialMap13NpcFollowerView>().Initialize(classId,
                    sorting.sortingLayerID, 0);
                follower.transform.position = avatar.transform.position + follower.GetComponent<OfficialMap13NpcFollowerView>().ModelOffset
                    + new Vector3(-0.8f - index * 0.45f, 0f, 0.01f + index * 0.001f);
                map13FollowerObjects[classId] = follower;
                index++;
            }
        }

        private void UpdateMap13FollowerObjects()
        {
            if ((mapClassId != 11 && mapClassId != 13) || avatar == null) return;
            int index = 0;
            foreach (int classId in progressionSave?.Save?.Player?.NpcFollowerClassIds ?? new System.Collections.Generic.List<int>())
            {
                if (!map13FollowerObjects.TryGetValue(classId, out GameObject follower) || follower == null) continue;
                Vector3 target = avatar.transform.position + follower.GetComponent<OfficialMap13NpcFollowerView>().ModelOffset
                    + new Vector3(-0.8f - index * 0.45f, 0f, 0.01f + index * 0.001f);
                follower.transform.position = Vector3.MoveTowards(follower.transform.position, target, 5f * Time.deltaTime);
                index++;
            }
        }

        [Serializable] private sealed class StoryNpcRemovalFields { public StoryNpcRemoval[] RemoveEntities; }
        [Serializable] private sealed class StoryNpcRemoval { public int EntityClassId; public StoryNpcRemovalPlayable StoryPlayableSelect; }
        [Serializable] private sealed class StoryNpcRemovalPlayable { public int Type; public string PreDefineKey; }

        private IEnumerator RemoveStoryEntitiesAfterPlayable(int[] classIds, StoryNpcRemoval[] removals, float waitSeconds, int nextNodeId)
        {
            Action<int> resume = storyResume;
            if (removals != null && entityView != null)
            {
                foreach (StoryNpcRemoval removal in removals)
                {
                    if (removal?.StoryPlayableSelect == null || removal.StoryPlayableSelect.Type == 0) continue;
                    foreach (int nodeId in storyEntityClasses.Where(value => value.Value == removal.EntityClassId)
                                 .Select(value => value.Key).ToArray())
                    {
                        if (!storyEntities.TryGetValue(nodeId, out GameObject entity) || entity == null) continue;
                        if (removal.EntityClassId == 8402 || entity.GetComponent<OfficialNativeMapNpcModel>() != null)
                            entityView.PlayStoryEntityAnimation(entity, "disappear_01");
                    }
                }
            }
            if (waitSeconds > 0f) yield return new WaitForSecondsRealtime(waitSeconds);
            RemoveStoryEntities(classIds);
            if (storyRunning) resume(nextNodeId);
        }

        private void RemoveStoryEntities(int[] classIds)
        {
            if (classIds == null || classIds.Length == 0) return;
            foreach (int nodeId in storyEntityClasses.Where(value => classIds.Contains(value.Value))
                         .Select(value => value.Key).ToArray())
            {
                if (storyEntities.TryGetValue(nodeId, out GameObject entity)) entityView.RemoveStoryEntity(entity);
                storyEntities.Remove(nodeId);
                storyEntityClasses.Remove(nodeId);
            }
        }

        private Vector2 ResolveStoryCameraPoint(Map10RuntimeStory story, Map10RuntimeStoryNode cameraNode)
        {
            Map10RuntimeStoryPort input = cameraNode.ports?.FirstOrDefault(value => value.name == "MoveToTargetPos");
            Map10RuntimeStoryConnection link = input?.connections?.FirstOrDefault();
            Map10RuntimeStoryNode targetNode = link == null ? null : FindStoryNode(story, link.nodeId);
            if (targetNode == null)
                return new Vector2(cameraNode.moveTargetX, cameraNode.moveTargetY);
            if (targetNode.type == "GetPosAroundWorldCamera")
            {
                StorySpatialNodeFields cameraFields = StorySpatialFields(targetNode);
                Vector3 viewPosition = nativeWorldCamera != null ? nativeWorldCamera.CameraControlBrain.GetViewPos()
                    : storyCameraActive ? storyCameraTarget : avatar.transform.position;
                return StoryGridPosition(viewPosition) + cameraFields.Offset;
            }
            if (targetNode.type == "GetPosAroundStoryObjectNode" || targetNode.type == "GetEntityPosNode")
                return ResolveStoryPositionNode(targetNode);
            return new Vector2(cameraNode.moveTargetX, cameraNode.moveTargetY);
        }

        private Vector2 ResolveStoryPositionNode(Map10RuntimeStoryNode node)
        {
            if (node.type == "GetPosAroundStoryObjectNode")
            {
                StorySpatialNodeFields fields = StorySpatialFields(node);
                if (storySpatial != null)
                    return ResolveRegisteredStoryPoint(fields.RegisterKey) + fields.Offset;
                Map10RuntimeEntity registered = fields.RegisterKey == "Fangjianbei"
                    ? mapEntities.Values.FirstOrDefault(value => value.EntityClassId == 6001)
                    : null;
                if (registered == null)
                    throw new InvalidDataException("Official Map10 story register key is not bound: " + fields.RegisterKey);
                return new Vector2(registered.Grid.X, registered.Grid.Y) + fields.Offset;
            }
            if (node.type != "GetEntityPosNode")
                throw new InvalidDataException("Unsupported official story position node: " + node.type);
            StorySpatialNodeFields positionFields = StorySpatialFields(node);
            // GetEntityBaseNode.GetEntityType.MainPlayer is 0. A stale LoEntityId
            // field is ignored for this mode by the official GetEntityPosNode.
            if (positionFields.SelectGetType == 0)
                return new Vector2(navigation.currentGrid.X, navigation.currentGrid.Y) + positionFields.Offset;
            if (positionFields.SelectGetType == 6)
            {
                if (storySpatial != null)
                    return ResolveStoryTalkCenter() + positionFields.Offset;
                GameObject storyNpc = storyEntities.OrderBy(value => value.Key).Select(value => value.Value)
                    .LastOrDefault(value => value != null);
                if (storyNpc != null) return StoryGridPosition(storyNpc.transform.position) + positionFields.Offset;
                if (storyContextEntity != null)
                    return new Vector2(storyContextEntity.Grid.X, storyContextEntity.Grid.Y) + positionFields.Offset;
            }
            else if (positionFields.SelectGetType == 4 || positionFields.SelectGetType == 5)
            {
                Map10RuntimeLogicTag tag = positionFields.SelectGetType == 5
                    ? mapLogicTags.Values.FirstOrDefault(value => value.Tag == positionFields.Tag) : null;
                int targetId = positionFields.SelectGetType == 4 ? positionFields.LoEntityId : tag?.LogicId ?? 0;
                if ((tag == null || tag.MapClass == mapClassId)
                    && mapEntities.TryGetValue(targetId, out Map10RuntimeEntity targetEntity))
                    return new Vector2(targetEntity.Grid.X, targetEntity.Grid.Y) + positionFields.Offset;
                string target = tag == null ? "logic entity " + targetId : "Map" + tag.MapClass + " " + positionFields.Tag;
                throw new InvalidDataException("Official story camera target is outside the loaded map: " + target);
            }
            throw new InvalidDataException("Official Map10 story camera target cannot be resolved: " + positionFields.Tag);
        }

        private Vector3 StoryWorldPoint(float x, float y)
        {
            return mapGridProjection.GridToWorld(x, y, -y * .001f - .1f);
        }

        private Vector2 StoryGridPosition(Vector3 world)
        {
            return mapGridProjection.WorldToGrid(world);
        }

        private void SetStoryWorldUiHidden(bool hidden)
        {
            if (ApplyNativeStoryUiHidden(hidden)) return;
            if (storyWorldUiHidden == hidden) return;
            storyWorldUiHidden = hidden;
            if (hud.ui != null) hud.ui.SetPanelActive("WorldCanvas", !hidden);
            if (miniMap.minimapImage != null) miniMap.minimapImage.gameObject.SetActive(!hidden);
        }

        private static Map10RuntimeStoryNode FindStoryNode(Map10RuntimeStory story, int nodeId) =>
            story?.nodes?.FirstOrDefault(value => value != null && value.id == nodeId);

        private static int StoryNext(Map10RuntimeStoryNode node, string portName)
        {
            Map10RuntimeStoryConnection connection = node?.ports?
                .FirstOrDefault(value => value.name == portName)?.connections?.FirstOrDefault();
            return connection == null ? 0 : connection.nodeId;
        }

        private static int StoryOptionId(Map10RuntimeStoryNode node, int index) =>
            node.options != null && index >= 0 && index < node.options.Length ? node.options[index] : 0;

        private bool EvaluateStoryIf(Map10RuntimeStory story, Map10RuntimeStoryNode node)
        {
            Map10RuntimeStoryNode input = FindStoryNode(story, StoryNext(node, "Input"));
            if (input == null)
                throw new InvalidDataException("Official Map" + mapClassId + " story condition input is missing: " + story.key);
            return EvaluateStoryBoolean(story, input);
        }

        private bool CanGetFixedStoryReward(int rewardId)
        {
            if (!fixedRewards.TryGetValue(rewardId, out Map10RuntimeFixedReward reward))
                throw new InvalidDataException("Official Map" + mapClassId + " fixed reward is missing: " + rewardId);
            for (int count = 0; count < reward.CanGetTimes; count++)
                if (!progressionSave.Save.Player.AppliedInventoryEventIds.Contains(FixedStoryRewardReceipt(rewardId, count)))
                    return true;
            return false;
        }

        private bool TryGrantFixedStoryReward(int rewardId, out string notice)
        {
            notice = string.Empty;
            if (!fixedRewards.TryGetValue(rewardId, out Map10RuntimeFixedReward reward))
                throw new InvalidDataException("Official Map" + mapClassId + " fixed reward is missing: " + rewardId);
            int claimIndex = -1;
            for (int count = 0; count < reward.CanGetTimes; count++)
                if (!progressionSave.Save.Player.AppliedInventoryEventIds.Contains(FixedStoryRewardReceipt(rewardId, count)))
                {
                    claimIndex = count;
                    break;
                }
            if (claimIndex < 0) return false;

            string receipt = FixedStoryRewardReceipt(rewardId, claimIndex);
            ProgressionResult result = progressionSave.ApplyInventoryTransaction(receipt, save =>
            {
                long now = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                foreach (Map10RuntimeAwardItem item in reward.Items)
                {
                    InventoryOperationResult granted = OfflineInventoryOperations.Grant(save.Player,
                        item.ItemId, item.Count, now);
                    if (!granted.IsApplied)
                        throw new InvalidOperationException("Official fixed story reward could not be applied: " + item.ItemId);
                }
            });
            if (result.Status != ProgressionResultStatus.Applied) return false;
            notice = "获得物品 " + string.Join("、", reward.Items.Select(value => value.ItemId + " ×" + value.Count));
            return true;
        }

        private string FixedStoryRewardReceipt(int rewardId, int claimIndex) =>
            rewardId == 5 && claimIndex == 0 ? "fixed_award:5"
                : MapReceiptPrefix + slotId + ":fixed-reward:" + rewardId + ":" + claimIndex;

        private bool CheckStoryMapEntityState(Map10RuntimeStoryNode node)
        {
            int logicId = node.loEntityId;
            if (!string.IsNullOrEmpty(node.entityTag))
                logicId = mapLogicTags.Values.FirstOrDefault(value => value.Tag == node.entityTag)?.LogicId ?? 0;
            if (logicId <= 0 || !mapEntities.TryGetValue(logicId, out Map10RuntimeEntity entity))
            {
                if (mapClassId == 13 && !string.IsNullOrEmpty(node.entityTag))
                {
                    Map10RuntimeMapLogicState virtualState = localSave.mapLogicStates.FirstOrDefault(value =>
                        value != null && value.Tag == node.entityTag);
                    return (virtualState?.State ?? 0) == node.entityState;
                }
                return false;
            }
            Map10RuntimeLogicTag tag = mapLogicTags.TryGetValue(logicId, out Map10RuntimeLogicTag byId)
                ? byId : mapLogicTags.Values.FirstOrDefault(value => value.LogicId == logicId);
            if (tag == null) return false;
            if (progressionSave.Save.World.CompletedEntityTags.Contains(tag.Tag)) return node.entityState < 0;
            Map10RuntimeMapLogicState saved = localSave.mapLogicStates.FirstOrDefault(value =>
                value != null && value.Tag == tag.Tag);
            return (saved?.State ?? entity.State) == node.entityState;
        }

        private static bool CompareStoryValues(int value, int target, int option)
        {
            switch (option)
            {
                case 0: return value == target;
                case 1: return value != target;
                case 2: return value > target;
                case 3: return value < target;
                case 4: return value >= target;
                case 5: return value <= target;
                default: throw new InvalidDataException("Unsupported official story comparison option: " + option);
            }
        }

        private void ShowStoryOptions(string storyName, Map10RuntimeStoryNode node, Action<int> selected)
        {
            if (node.options == null || node.options.Length == 0 || node.options.Length > 5)
                throw new InvalidDataException("Official Map10 story option count is invalid: " + storyName);
            storyOptionsWaiting = true;
            storyOptionCount = node.options.Length;
            storyOptionSelected = selected;
            hud.ui.SetOptionChoicesVisible(true);
            hud.ui.SetPanelActive("OptionTalkDialog", true);
            for (int index = 0; index < 5; index++)
            {
                string root = StoryOptionSlotPath(index);
                bool active = index < storyOptionCount;
                hud.ui.SetNodeActive("OptionTalkDialog", root, active);
                if (!active) continue;
                int optionId = StoryOptionId(node, index);
                if (!storyOptions.TryGetValue(StoryOptionKey(storyName, optionId), out Map10RuntimeStoryOption option))
                    throw new InvalidDataException("Official Map10 story option is missing: " + storyName + "/" + optionId);
                hud.ui.SetText("OptionTalkDialog", root + "/Content/OptionText/Text", FormatStoryOption(node, index, option.Text));
                hud.ui.SetNodeActive("OptionTalkDialog", root + "/Content/OptionText", true);
                hud.ui.SetNodeActive("OptionTalkDialog", root + "/Content/OptionRemainTimeText", false);
                hud.ui.SetNodeActive("OptionTalkDialog", root + "/Content/OptionText/Tip", !string.IsNullOrEmpty(option.MinorText));
                hud.ui.SetText("OptionTalkDialog", root + "/Content/OptionText/Tip", option.MinorText);
                hud.ui.SetNodeActive("OptionTalkDialog", root + "/Content/DotGroup", false);
                Sprite icon = hud.uiCatalog.FindSprite(option.Icon);
                if (icon != null) hud.ui.SetSprite("OptionTalkDialog", root + "/Content/TypeImg", icon);
                GameObject item = hud.ui.Find("OptionTalkDialog", root);
                Button button = item == null ? null : item.GetComponent<Button>();
                if (button == null) throw new InvalidDataException("Official Map10 option button is missing: " + root);
                int capturedIndex = index;
                button.onClick.RemoveAllListeners();
                button.onClick.AddListener(() => SelectStoryOption(capturedIndex));
            }
        }

        private void SelectStoryOption(int index)
        {
            if (!storyOptionsWaiting || index < 0 || index >= storyOptionCount) return;
            storyOptionsWaiting = false;
            hud.ui.SetOptionChoicesVisible(false);
            hud.ui.SetPanelActive("OptionTalkDialog", false);
            optionDialoguePortraits?.Clear();
            for (int i = 0; i < 5; i++) hud.ui.SetNodeActive("OptionTalkDialog", StoryOptionSlotPath(i), false);
            Action<int> selected = storyOptionSelected;
            storyOptionSelected = null;
            selected?.Invoke(index);
        }

        private static string StoryOptionSlotPath(int index)
        {
            const string root = "/OptionTalkDialog/OptionSlots/Content/OptionItem ";
            return index == 0 ? root : root + " (" + index + ")";
        }

        private GameObject mapEntityObject(int placementId)
        {
            GameObject entity = entityView == null ? null : entityView.FindEntityObject(placementId);
            if (entity != null) entity.SetActive(false);
            return entity;
        }

        private void FinishStoryGraph()
        {
            FinishStoryGraph(true);
        }

        private void FinishStoryGraph(bool invokeCompletion)
        {
            ClearNativeStoryNpcs();
            CancelStoryCameraDrag();
            CancelNativeStoryCamera();
            storyModule?.Cancel();
            CleanStoryTimelines();
            storyMasks?.Manager.Reset();
            storyResume = null;
            storyBattleResultWait = null;
            storyWaitingForMapClick = false;
            navigation.UnlockPlayerMovementForStory();
            if (mapClassId == 13 || mapClassId == 16) CleanMainlineStoryPlayables();
            StopMapDialogueVoice();
            Action completed = invokeCompletion ? storyFinished : null;
            if (!invokeCompletion && MapProfile.HasNativeUi && !string.IsNullOrEmpty(activeStoryRootKey)
                && progressionSave.StoryStatus(activeStoryRootKey) == 1)
                SetStoryStatus(activeStoryRootKey, 0);
            SetStoryWorldUiHidden(false);
            hud.ui.NativeWindows?.SceneUi.ResetStory();
            storyCameraActive = false;
            nativeWorldCamera?.StoryCamera.Reset();
            nativeStoryClickBlock?.Reset();
            if (nativeWorldCamera == null && worldCamera != null) worldCamera.orthographicSize = DefaultWorldCameraSize();
            cameraVelocity = Vector3.zero;
            storyCameraVelocity = Vector3.zero;
            if (storyHiddenContextEntity != null) storyHiddenContextEntity.SetActive(true);
            storyHiddenContextEntity = null;
            foreach (GameObject entity in storyEntities.Values) entityView.RemoveStoryEntity(entity);
            storyEntities.Clear();
            storyEntityClasses.Clear();
            hud.ui.SetPanelActive("TalkDialog", false);
            hud.ui.SetPanelActive("OptionTalkDialog", false);
            dialoguePortraits?.Clear();
            optionDialoguePortraits?.Clear();
            activeStory = null;
            storyContextEntity = null;
            storyFinished = null;
            storyRunning = false;
            storyOptionsWaiting = false;
            storyOptionSelected = null;
            activeStoryRootKey = string.Empty;
            completed?.Invoke();
            if (invokeCompletion) EvaluateAutoStartStories();
        }

        private int storyAutoTriggerLastRegion = -1;
        internal string LastOpenedStoryWindowPath { get; private set; }
        public bool AutoStartPaused { get; set; }

        private int QueryStoryMapRegion(MapGridPoint position) => QueryMap13StoryRegion(position);

        private bool IsStoryRegionActivated(int regionId)
        {
            if (regionId < 0 || progressionSave == null) return false;
            return regions != null && regions.IsPublicRegion(regionId);
        }

        private IEnumerator ContinueStoryWhenRegionActivated(int regionId, int nextNodeId)
        {
            Action<int> resume = storyResume;
            while (storyRunning && !IsStoryRegionActivated(regionId)) yield return null;
            if (storyRunning) resume(nextNodeId);
        }

        private bool IsStoryWindowOpen(string windowPath)
        {
            if (string.IsNullOrEmpty(windowPath) || hud?.ui == null) return false;
            if (hud.ui.NativeWindows != null) return hud.ui.NativeWindows.Find(windowPath);
            if (windowPath.EndsWith("OptionTalkDialog", StringComparison.Ordinal))
                return hud.ui.Find("OptionTalkDialog", "/OptionTalkDialog")?.activeInHierarchy ?? false;
            return string.Equals(LastOpenedStoryWindowPath, windowPath, StringComparison.Ordinal);
        }

        private void OpenStoryWindow(string windowPath)
        {
            LastOpenedStoryWindowPath = windowPath;
        }

        private void CloseStoryWindow(string windowPath, bool instant = false)
        {
            if (string.IsNullOrEmpty(windowPath)) return;
            hud?.ui?.NativeWindows?.Close(windowPath, instant);
            if (string.Equals(LastOpenedStoryWindowPath, windowPath, StringComparison.Ordinal))
                LastOpenedStoryWindowPath = null;
            if (windowPath.EndsWith("OptionTalkDialog", StringComparison.Ordinal) && hud?.ui != null)
            {
                storyOptionsWaiting = false;
                storyOptionSelected = null;
                hud.ui.SetOptionChoicesVisible(false);
                if (hud.ui.NativeWindows == null) hud.ui.SetPanelActive("OptionTalkDialog", false);
                optionDialoguePortraits?.Clear();
            }
        }

        private void CloseAllStoryWindows(string excludeWindowPath, bool instant = false)
        {
            hud?.ui?.NativeWindows?.CloseAll(excludeWindowPath, instant);
            if (!string.IsNullOrEmpty(LastOpenedStoryWindowPath)
                && !string.Equals(LastOpenedStoryWindowPath, excludeWindowPath, StringComparison.Ordinal))
                LastOpenedStoryWindowPath = null;
            if (string.IsNullOrEmpty(excludeWindowPath)
                || !excludeWindowPath.EndsWith("OptionTalkDialog", StringComparison.Ordinal))
                CloseStoryWindow("Story/OptionTalkDialog");
            hud?.CloseNativeWorldFunctions();
            miniMap?.CloseNativeFullMiniMap();
        }

        private void EvaluateAutoStartStories()
        {
            if (AutoStartPaused || session == null || closed || storyRunning || dialogueWaiting
                || battleController != null || mapClassId != 11)
                return;
            int currentRegion = QueryStoryMapRegion(navigation.currentGrid);
            try
            {
                foreach (Map10RuntimeStory candidate in stories.Values
                    .Where(story => story != null && story.autoRunOnMeetCondition)
                    .OrderBy(story => story.order)
                    .ThenBy(story => story.key, StringComparer.Ordinal))
                {
                    if (candidate.maxCount >= 0 && GetStoryPlayCount(candidate.key) >= candidate.maxCount) continue;
                    if (!CanAutoStartStory(candidate)) continue;
                    StartStoryGraph(candidate.key, null, null);
                    break;
                }
            }
            finally
            {
                if (currentRegion >= 0) storyAutoTriggerLastRegion = currentRegion;
            }
        }

        private bool CanAutoStartStory(Map10RuntimeStory story)
        {
            Map10RuntimeStoryNode startNode = FindStoryNode(story, story.entryNodeId);
            if (startNode != null)
            {
                int startCanStart = StoryNext(startNode, "CanStart");
                if (startCanStart > 0 && !EvaluateStoryBoolean(story, FindStoryNode(story, startCanStart)))
                    return false;
            }
            Map10RuntimeStoryNode waitNode = story.nodes?.FirstOrDefault(node =>
                node != null && node.type == "WaitStartStoryNode");
            if (waitNode == null) return false;
            int waitCanStart = StoryNext(waitNode, "CanStart");
            if (waitCanStart > 0 && !EvaluateStoryBoolean(story, FindStoryNode(story, waitCanStart)))
                return false;
            int currentId = StoryNext(waitNode, "Exit");
            int guard = 0;
            while (currentId > 0 && guard++ < 64)
            {
                Map10RuntimeStoryNode condNode = FindStoryNode(story, currentId);
                if (condNode == null) return false;
                if (condNode.type == "FinishStoryConditionNode") return true;
                if (!EvaluateStoryBoolean(story, condNode)) return false;
                int nextId = StoryNext(condNode, "Output");
                currentId = nextId > 0 ? nextId : StoryNext(condNode, "Exit");
            }
            return true;
        }

        private void AbortStoryGraph()
        {
            FinishStoryGraph(false);
            if (nativeDialogActive) FinishNativeDialog();
        }
    }
}
