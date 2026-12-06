using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using Zjcs.Official.MapTracking;
using Zjcs.Official.World.NativeTerrain.Common;
using Zjcs.Offline.World.MapTracking;
using static Zjcs.Offline.World.MapTracking.SharedMapTrackingFacts;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private sealed partial class MainlineMapTracking
        {
            long tracedTask { get => retained.Task; set => retained.Task=value; }
            int tracedEntity { get => retained.Entity; set => retained.Entity=value; }
            int tracedRegion { get => retained.Region; set => retained.Region=value; }
            int tracedMap { get => retained.Map; set => retained.Map=value; }
            public bool IsTaskTracked => tracedTask != 0;
            public bool CanTrackCurrentTask
            {
                get
                {
                    if (currentTask == null || !Zjcs.Offline.HomeHudUI.OfflineHomeMainlineTaskData.LoadDefault().Task((int)currentTask.TaskId).IsAllowTrace) return false;
                    var condition = currentTask.Definition.finishCondition;
                    if (condition.type == "WorldMapProgressCondition")
                        return condition.mapClassId == host.mapClassId || TryJumpable(condition.mapClassId, condition.region, out _);
                    if (condition.type != "MapLogicEntityEndByTagCondition") return false;
                    object tag = Call(facts.Parser("MapLogicEntityTagInfo"), "Get", condition.tag);
                    return tag != null && (int)Get(tag, "MapClass") == host.mapClassId;
                }
            }
            bool AreaActive(int area) => (bool)Call(host.mainlineSharedPlayer, "AreaIsActived", host.mapClassId, area);
            public bool TrackItem(int item, long required)
            {
                var location = facts.Data["ItemMapLocations"].FirstOrDefault(row => (int)row["ItemId"] == item)?["Data"];
                var map = location?["AreaDatas"]?.FirstOrDefault(row => (int)row["MapClassId"] == host.mapClassId);
                if (map == null) return false;
                if (!TryMaxPublicAreas(item,out var areas)) return false;
                View.Data.AddData(DirectionGuiderDataType.MapItemGuiderData, new MapEntityGuiderItemData {
                    Facts = facts, MapClassId = host.mapClassId, ItemId = item, RequireCount = required, AreaList = areas });
                return true;
            }
            public bool TrackMonster(int monster, ITrackingTask task)
            {
                if (task == null) return false;
                var maps = Call(facts.Singleton("MapRegionEntityInfoManager"), "GetPublicMapAreaDictByMonsterId", monster) as IDictionary;
                if (maps == null || !maps.Contains(host.mapClassId)) return false;
                var areas = ((IEnumerable)maps[host.mapClassId]).Cast<int>().Where(AreaActive).OrderByDescending(value => value).ToList();
                if (areas.Count == 0) return false;
                tasks[task.TaskId] = task;
                externalTaskProgress[task.TaskId] = task.GetProgress();
                MapEntityGuiderMonsterData data = new MapEntityGuiderTaskMonsterData { TaskData = task };
                data.Facts = facts; data.MapClassId = host.mapClassId; data.MonsterId = monster; data.AreaList = areas;
                View.Data.AddData(DirectionGuiderDataType.MapMonsterGuiderData, data);
                return true;
            }
            public bool TrackEntity(int placement)
            {
                if (facts.Placement(host.mapClassId, placement) == null) return false;
                View.Data.AddData(DirectionGuiderDataType.MapEntityInteractionGuiderData, new MapPosListGuiderData {
                    Facts = facts, MapClassId = host.mapClassId, LogicEntityId = placement,
                    DirectionType = MapBasePosListGuiderData.MapDirectionType.Entity });
                return true;
            }
            public bool TrackCurrentTask()
            {
                if (!CanTrackCurrentTask) return false;
                var condition = currentTask.Definition.finishCondition;
                if (condition.type == "WorldMapProgressCondition")
                {
                    tracedTask = currentTask.TaskId; tracedMap = condition.mapClassId; tracedRegion = condition.region; tracedEntity = 0;
                    return RefreshRegionTrace();
                }
                if (condition.type == "MapLogicEntityEndByTagCondition")
                {
                    object tag = Call(facts.Parser("MapLogicEntityTagInfo"), "Get", condition.tag);
                    if (tag == null || (int)Get(tag, "MapClass") != host.mapClassId) return false;
                    tracedTask = currentTask.TaskId; tracedMap = host.mapClassId; tracedRegion = -1; tracedEntity = (int)Get(tag, "LogicId");
                    StartEntityTrace(tracedEntity, MapBasePosListGuiderData.MapDirectionType.Entity);
                    return true;
                }
                return false;
            }
            void StartEntityTrace(int placement, MapBasePosListGuiderData.MapDirectionType direction)
            {
                View.Data.RemoveData(DirectionGuiderDataType.MapPosListGuiderData);
                View.Data.AddData(DirectionGuiderDataType.MapPosListGuiderData, new MapPosListGuiderData {
                    Facts = facts, MapClassId = host.mapClassId, LogicEntityId = placement, DirectionType = direction });
            }
            void StartPositionTrace(Pos2d position)
            {
                View.Data.RemoveData(DirectionGuiderDataType.MapPosListGuiderData);
                View.Data.AddData(DirectionGuiderDataType.MapPosListGuiderData, new MapFixedPosListGuiderData {
                    Facts = facts, MapClassId = host.mapClassId, Pos = position,
                    DirectionType = MapBasePosListGuiderData.MapDirectionType.MapRegion });
            }
            bool RefreshRegionTrace()
            {
                bool privateRegion = host.miniMap.miniMapWorldData.GetRegion(host.mapClassId, tracedRegion) != null && host.OriginalRegionStatus(tracedRegion) == 1;
                int nearest = privateRegion ? PrivateNearest(tracedRegion) : -1;
                object condition = null;
                Pos2d fixedPosition = Pos2d.Zero;
                if (privateRegion && nearest < 1)
                {
                    object[] args = { host.mapClassId, tracedRegion, null };
                    if ((bool)Call(facts.Parser("MapRegionTaskInfo"), "TryGetMapRegionTaskInfos", args))
                        foreach (object row in (IEnumerable)args[2])
                        {
                            condition = Call(facts.Parser("ConditionInfo"), "GetCondition", (int)Get(row, "TaskConditionId"));
                            if (condition == null || (bool)Call(condition, "IsMet", Activator.CreateInstance(
                                host.mainlineSharedWorld.Assemblies.CommonType("ICondition+DataHub"),host.mainlineSharedPlayer))) continue;
                            string tag = (string)Get(row, "LoEntityTag");
                            if (!string.IsNullOrEmpty(tag))
                            {
                                object value = Call(facts.Parser("MapLogicEntityTagInfo"), "Get", tag);
                                if (value != null) { nearest = (int)Get(value, "LogicId"); break; }
                            }
                            fixedPosition = Grid(Get(row, "TargetPos"));
                            if (fixedPosition != Pos2d.Zero) break;
                        }
                }
                if ((tracedMap != host.mapClassId || host.miniMap.miniMapWorldData.GridToRegion(host.mapClassId, world.PlayerGrid) != tracedRegion) && TryJumpable(tracedMap, tracedRegion, out Pos2d jump))
                { StartPositionTrace(jump); return true; }
                if (nearest > 0) { StartEntityTrace(nearest, MapBasePosListGuiderData.MapDirectionType.MapRegion); return true; }
                if (fixedPosition != Pos2d.Zero) { StartPositionTrace(fixedPosition); return true; }
                CancelTaskTrace(); return false;
            }
            object LiveEntity(int placement)
            {
                foreach (DictionaryEntry pair in (IDictionary)Get(host.mainlineSharedWorld.Root.Container, "EntityDict"))
                    if (host.mainlineSharedWorld.GetPlacementId(pair.Key) == placement) return pair.Value;
                return null;
            }
            int PrivateNearest(int region)
            {
                if (region < 0) return -1;
                var placements = Call(facts.Singleton("MapRegionEntityInfoManager"), "GetContainerEntityInfos", host.mapClassId) as IDictionary;
                if (placements == null) return -1;
                int distance = int.MaxValue, nearest = -1;
                foreach (DictionaryEntry pair in placements)
                {
                    object wrap = pair.Value, pos = Get(wrap, "PosInfo");
                    if ((int)Get(pos, "Region") != region || !(bool)Get(Get(wrap, "PrivateMapSupportData"), "SupportSpawnInMap")) continue;
                    int id = (int)Get(wrap, "LoEntityId");
                    object entity = LiveEntity(id);
                    if (entity != null)
                    {
                        object visible = facts.Component(entity, "IClientVisibilityHandler");
                        if (visible != null && !(bool)Get(visible, "Visible")) continue;
                    }
                    object extension = Call(facts.Parser("EntityExtendParameterInfo"), "Get", (int)Get(Get(wrap, "DefSpawnEntityInfo"), "ClassId"));
                    if ((int)Get(extension, "Progress") == 0) continue;
                    if (entity != null)
                    {
                        var stage = facts.Component(entity, "WorldStageComponent");
                        if ((int)Get(extension, "CompleteState") == (int)Get(stage, "State")) continue;
                    }
                    else
                    {
                        object visibility = facts.Component(Get(host.mainlineSharedWorld.Root.Container, "RootEntity"), "GridVisibilityAgentComponent");
                        if (facts.EntityBody(host.mapClassId, id).Any(p => (bool)Call(visibility, "GetPosVisibility",
                            Activator.CreateInstance(host.mainlineSharedWorld.Assemblies.CommonType("Pos2d"), p.X, p.Y)))) continue;
                    }
                    int next = Pos2d.Distance(world.PlayerGrid, Grid(Get(pos, "Pos")));
                    if (next < distance) { distance = next; nearest = (int)pair.Key; }
                }
                return nearest;
            }
            bool TryJumpable(int map, int region, out Pos2d position)
            {
                object character = facts.Component(host.mainlineSharedWorld.ClientCharacter, "IMapCharacter");
                foreach (DictionaryEntry pair in (IDictionary)Get(host.mainlineSharedWorld.Root.Container, "EntityDict"))
                {
                    object jumpable = facts.Component(pair.Value, "IMapJumpablePublicEntity");
                    if (jumpable != null && (bool)Call(jumpable, "CanJumpTo", character, map, region))
                    { position = Grid(Get(jumpable, "EntityPos")); return true; }
                }
                position = default; return false;
            }
            void TraceTargetChanged()
            {
                if (tracedTask == 0 || View == null) return;
                if (currentTask?.TaskId != tracedTask) { CancelTaskTrace(); return; }
                if (tracedRegion >= 0) { RefreshRegionTrace(); return; }
                if (tracedMap != host.mapClassId) { CancelTaskTrace(); return; }
                if (host.localSave.completedEntityPlacements.Contains(tracedEntity)) { CancelTaskTrace(); return; }
                var entity = LiveEntity(tracedEntity);
                if (entity == null) return;
                object stage = facts.Component(entity, "WorldStageComponent");
                object wrap = facts.Placement(host.mapClassId, tracedEntity);
                object extension = Call(facts.Parser("EntityExtendParameterInfo"), "Get", (int)Get(Get(wrap, "DefSpawnEntityInfo"), "ClassId"));
                if ((int)Get(extension, "CompleteState") == (int)Get(stage, "State") || (bool)Get(entity, "Ended")) CancelTaskTrace();
            }
            public void CancelTaskTrace()
            {
                tracedTask = 0; tracedRegion = -1; tracedEntity = 0;
                View.Data.RemoveData(DirectionGuiderDataType.MapPosListGuiderData);
            }
            public void Cancel()
            {
                Stop(); CancelTaskTrace();
                foreach (var type in new[] { DirectionGuiderDataType.MapItemGuiderData, DirectionGuiderDataType.MapMonsterGuiderData, DirectionGuiderDataType.MapEntityInteractionGuiderData }) View.Data.RemoveData(type);
            }
        }
    }
}
