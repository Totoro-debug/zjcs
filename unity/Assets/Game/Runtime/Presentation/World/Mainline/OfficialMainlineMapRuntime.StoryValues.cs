using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using UnityEngine;
using Newtonsoft.Json.Linq;
using Zjcs.Offline.World;
using Zjcs.Official.World.NativeLabelUI;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private Dictionary<int, string> dialogueOverrides;
        private MainlineRegionGridData map14StoryRegionLabels;
        private bool dialogueVoiceSuppressed;

        [Serializable] private sealed class StoryValueFields
        {
            public int ItemId, HandInItemId, RequireCount, ActionType, GoByNodeId, GotoId, DialogId, Order, ShowOptionsAtBegin;
            public int LoEntityId, State, TransferType, mNeedWaitLogicComplete, IsSkipStageOperation;
            public string GoTo;
            public string Tag;
            public StoryItemRequirement[] ItemConfigs;
            public StorySerializableValue[] Params;
        }
        [Serializable] private sealed class StoryMapPosition { public int X, Y; }
        [Serializable] private sealed class StoryMapPositionFields
        {
            public StoryMapPosition mTargetPos;
            public int mDistance;
        }
        [Serializable] private sealed class StoryItemRequirement { public int ItemId; public long ItemCount; }
        [Serializable] private sealed class StoryDialogFields { public int DialogId, Order; }
        [Serializable] private sealed class StoryWindowPrefabFields { public string mWindowPath, mPrefabGUID; }
        [Serializable] private sealed class StoryBooleanFields
        {
            public int Input, MapClassId, RegionId, State, LoEntityId, SceneType, Target, SubRank, Furniture, Type, IsOn;
            public string Tag, StoryUIKey, StoryNodeKey;
            public StoryWindowPrefabFields WindowPrefab, ExcludeWindowPrefab;
        }
        [Serializable] private sealed class StoryTransferFields
        {
            public string LoEntityTag;
            public int MapClassId, LoEntityId, IsFastTransfer, Direction;
        }
        [Serializable] private sealed class StorySerializableValue
        {
            public int mValueType, mInt;
            public long mLong;
            public float mFloat;
            public double mDouble;
            public int mBool;
            public string mString;
        }
        [Serializable] private sealed class StoryPropertyFields { public StoryPropertyReferences references; }
        [Serializable] private sealed class StoryPropertyReferences { public StoryPropertyReference[] RefIds; }
        [Serializable] private sealed class StoryPropertyReference { public StoryPropertyData data; }
        [Serializable] private sealed class StoryPropertyData { public string Name, Value; }

        private static StoryValueFields StoryFields(Map10RuntimeStoryNode node) =>
            JsonUtility.FromJson<StoryValueFields>(node.sourceJson);

        private MapGridPoint ResolveStoryMapPosition(Map10RuntimeStory story, Map10RuntimeStoryNode node,
            string inputPort)
        {
            int sourceId = StoryNext(node, inputPort);
            if (sourceId > 0)
            {
                object value = EvaluateStoryValue(story, FindStoryNode(story, sourceId));
                if (value is MapGridPoint grid) return grid;
                if (value is Vector2 vector) return ConvertStoryVectorPositionToGrid(vector);
                throw new InvalidDataException("Official story map position has an unsupported value: " + node.type);
            }
            StoryMapPositionFields fields = JsonUtility.FromJson<StoryMapPositionFields>(node.sourceJson);
            if (fields?.mTargetPos == null)
                throw new InvalidDataException("Official story map position is missing: " + node.type);
            return new MapGridPoint(fields.mTargetPos.X, fields.mTargetPos.Y);
        }

        private Map10RuntimeEntity ResolveStoryEntityReference(Map10RuntimeStory story, Map10RuntimeStoryNode source)
        {
            if (source?.type == "GetNearestEntityNode") return ResolveNearestStoryEntity(source);
            if (source == null || source.type != "GetEntityNode")
                throw new InvalidDataException("Official story entity reference is not a GetEntityNode.");
            StorySpatialNodeFields fields = StorySpatialFields(source);
            if (fields.SelectGetType == 0)
                return new Map10RuntimeEntity(StoryPlayerPlacementId, navigation.currentGrid);
            int placementId = fields.SelectGetType == 4 ? fields.LoEntityId : 0;
            if (fields.SelectGetType == 5)
                placementId = mapLogicTags.Values.FirstOrDefault(value => value.MapClass == mapClassId
                    && value.Tag == fields.Tag)?.LogicId ?? 0;
            if (placementId <= 0 || !mapEntities.TryGetValue(placementId, out Map10RuntimeEntity entity))
                throw new InvalidDataException("Official story entity is not present in Map" + mapClassId + ": "
                    + (string.IsNullOrEmpty(fields.Tag) ? fields.LoEntityId.ToString(CultureInfo.InvariantCulture) : fields.Tag));
            return entity;
        }

        private Map10RuntimeEntity ResolveStoryEntityPort(Map10RuntimeStory story, Map10RuntimeStoryNode node,
            string portName)
        {
            int sourceId = StoryNext(node, portName);
            if (sourceId <= 0) throw new InvalidDataException("Official story entity input is not connected: " + node.type);
            return ResolveStoryEntityReference(story, FindStoryNode(story, sourceId));
        }

        internal static int OfficialStoryManhattanDistance(MapGridPoint left, MapGridPoint right) =>
            Math.Abs(left.X - right.X) + Math.Abs(left.Y - right.Y);

        internal static int OfficialStoryArrivalDistance(int configuredDistance) => Math.Max(configuredDistance, 1);

        private bool CanStoryClickGrid(MapGridPoint target)
        {
            if (target.X == 0 && target.Y == 0) return false;
            foreach (Map10RuntimeEntity entity in mapEntities.Values.Where(value => value.Grid.Equals(target)))
            {
                if (!entityTemplates.TryGetValue(entity.EntityClassId, out Map10RuntimeEntityTemplate template))
                    return false;
                if (!template.Components.Any(component => component.Type == "WorldStageComponent"))
                    return false;
            }
            return true;
        }

        private MainlineRegionGridData Map14StoryRegionLabels()
        {
            if (map14StoryRegionLabels != null) return map14StoryRegionLabels;
            var data = MainlineRegionGridData.Load<MainlineRegionGridData>("Map14/Native/region-label-data", 14);
            if (data.width != 280 || data.height != 280)
                throw new InvalidDataException("Official Map14 region label grid does not match its pinned map.");
            return map14StoryRegionLabels = data;
        }

        private int QueryMap14StoryRegion(Vector3 position) => Map14StoryRegionLabels().QueryRegion(position);

        internal static Zjcs.Offline.World.MapGridPoint ConvertStoryVectorPositionToGrid(Vector2 position) =>
            new Zjcs.Offline.World.MapGridPoint((int)position.x, (int)position.y);

        private long StoryItemCount(int itemId) => progressionSave.Save.Player.Inventory
            .FirstOrDefault(value => value.ItemId == itemId)?.Count ?? 0;

        private bool IsPlayerInStoryMap(int targetMap, int targetRegion) =>
            session != null && avatar != null && mapClassId == targetMap
            && (targetRegion == -1 || mapLifecycle.IsInStoryRegion(targetRegion));

        private bool EvaluateStoryBoolean(Map10RuntimeStory story, Map10RuntimeStoryNode input, int depth = 0)
        {
            if (input == null || depth > 64) throw new InvalidDataException("Invalid official story condition graph.");
            switch (input.type)
            {
                case "QueryPlayerConditionNode":
                case "PlayerConditionNode":
                    if ((mapClassId != 11 && mapClassId != 13 && mapClassId != 16) || playerConditionEvaluator == null)
                        throw new InvalidDataException("Official player conditions are not loaded for Map" + mapClassId + ".");
                    if (!string.IsNullOrEmpty(input.playerConditionType))
                    {
                        return playerConditionEvaluator.Evaluate(input.playerConditionType,
                            input.playerConditionParam, input.playerConditionIds, input.playerConditionNot);
                    }
                    JObject nodeJson = string.IsNullOrWhiteSpace(input.sourceJson)
                        ? new JObject()
                        : JObject.Parse(input.sourceJson);
                    string condType = (string)nodeJson["Type"];
                    int notFlag = (int?)nodeJson["Not"] ?? 0;
                    string paramRaw = (string)nodeJson["Param"];
                    JObject paramObj = string.IsNullOrWhiteSpace(paramRaw) ? new JObject() : JObject.Parse(paramRaw);
                    int[] compositeIds = paramObj["ids"] is JArray idArray
                        ? idArray.Select(token => (int)token).ToArray()
                        : null;
                    var parsedParams = new Map13RuntimePlayerConditionData
                    {
                        ItemId = (int?)paramObj["ItemId"] ?? 0,
                        ClassId = (int?)paramObj["ClassId"] ?? 0,
                        Count = (int?)paramObj["Count"] ?? 0,
                        StageId = (int?)paramObj["StageId"] ?? 0,
                        MapClassId = (int?)paramObj["MapClassId"] ?? 0,
                        Region = (int?)paramObj["Region"] ?? 0,
                        Progress = (int?)paramObj["Progress"] ?? 0,
                        EntryIndex = (int?)paramObj["EntryIndex"] ?? 0,
                        TargetLayer = (int?)paramObj["TargetLayer"] ?? 0,
                        Level = (int?)paramObj["Level"] ?? 0,
                        Op = (string)paramObj["Op"],
                        StoryKey = (string)paramObj["StoryKey"],
                        Status = (string)paramObj["Status"],
                        Tag = (string)paramObj["Tag"],
                        SubRank = (string)paramObj["SubRank"],
                        ItemType = (string)paramObj["ItemType"]
                    };
                    return playerConditionEvaluator.Evaluate(condType, parsedParams, compositeIds, notFlag);
                case "AndNode":
                    Map10RuntimeStoryConnection[] connections = input.ports?.FirstOrDefault(value => value.name == "Input")?.connections;
                    return OfficialStoryAll(connections?.Select(value => EvaluateStoryBoolean(story,
                        FindStoryNode(story, value.nodeId), depth + 1)));
                case "OrNode":
                    Map10RuntimeStoryConnection[] alternatives = input.ports?.FirstOrDefault(value => value.name == "Input")?.connections;
                    return OfficialStoryAny(alternatives?.Select(value => EvaluateStoryBoolean(story,
                        FindStoryNode(story, value.nodeId), depth + 1)));
                case "NotNode":
                    int argument = StoryNext(input, "Input");
                    return !(argument > 0 ? EvaluateStoryBoolean(story, FindStoryNode(story, argument), depth + 1)
                        : JsonUtility.FromJson<StoryBooleanFields>(input.sourceJson).Input != 0);
                case "IsStoryStateNode":
                case "WaitStoryInStateConditionNode":
                    return progressionSave != null && progressionSave.StoryStatus(input.storyName) == input.storyStatus;
                case "WaitMapEntityInStateConditionNode":
                    StoryBooleanFields waitEntity = JsonUtility.FromJson<StoryBooleanFields>(input.sourceJson);
                    int waitLogicId = waitEntity != null && !string.IsNullOrEmpty(waitEntity.Tag)
                        ? (mapLogicTags.Values.FirstOrDefault(v => v.Tag == waitEntity.Tag)?.LogicId ?? waitEntity.LoEntityId)
                        : (waitEntity?.LoEntityId ?? 0);
                    if (waitLogicId <= 0 || !mapEntities.TryGetValue(waitLogicId, out Map10RuntimeEntity wEntity))
                        return false;
                    Map10RuntimeLogicTag wTag = mapLogicTags.TryGetValue(waitLogicId, out Map10RuntimeLogicTag wById)
                        ? wById : mapLogicTags.Values.FirstOrDefault(v => v.LogicId == waitLogicId);
                    Map10RuntimeMapLogicState wSaved = wTag == null ? null
                        : localSave.mapLogicStates.FirstOrDefault(v => v != null && v.Tag == wTag.Tag);
                    int wCurrentState = wTag != null && progressionSave.Save.World.CompletedEntityTags.Contains(wTag.Tag)
                        ? -1 : wSaved?.State ?? wEntity.State;
                    return wCurrentState == (waitEntity?.State ?? 0);
                case "IsProfessionNode":
                    if (mapClassId != 13 || progressionSave == null)
                        throw new InvalidDataException("Official profession conditions are not loaded for Map" + mapClassId + ".");
                    return progressionSave.Save.Player.Wardrobe != null
                        && OfficialStoryProfessionMatches(progressionSave.Save.Player.Wardrobe.Profession,
                            JsonUtility.FromJson<StoryBooleanFields>(input.sourceJson).Target);
                case "ProfessionCanPromoteNode":
                    if (mapClassId != 13 || progressionSave == null) return false;
                    StoryProfessionRankFields promoteFields = JsonUtility.FromJson<StoryProfessionRankFields>(input.sourceJson);
                    string rankName = promoteFields?.RankProperty?.mName ?? "Rank";
                    if (!storyProperties.TryGetValue(story.key, out Dictionary<string, string> rankProperties)
                        || !rankProperties.TryGetValue(rankName, out string rankText)
                        || !int.TryParse(rankText, NumberStyles.Integer, CultureInfo.InvariantCulture, out int targetRank))
                        return false;
                    return progressionSave.Save.Player.MaxProfessionRank >= targetRank;
                case "IsTriggeredNode":
                    StoryTriggerFields trigger = JsonUtility.FromJson<StoryTriggerFields>(input.sourceJson);
                    if (mapClassId != 13 || trigger == null
                        || input.ports?.Any(port => port.name == "Key" && port.connections?.Length > 0) == true)
                        throw new InvalidDataException("Unsupported official story trigger query in Map" + mapClassId + ".");
                    return storyBlackboards.TryGetValue(story.key, out HashSet<string> activeTriggers)
                        && OfficialStoryTriggerIsSet(activeTriggers, trigger.Key);
                case "IsInTargetMapNode":
                    StoryBooleanFields targetMap = JsonUtility.FromJson<StoryBooleanFields>(input.sourceJson);
                    return IsPlayerInStoryMap(targetMap.MapClassId, targetMap.RegionId);
                case "QueryPlayerContainsItemNode":
                    return StoryFields(input).ItemConfigs.All(value => StoryItemCount(value.ItemId) >= value.ItemCount);
                case "CanGetFixedRewardNode": return CanGetFixedStoryReward(input.fixedRewardId);
                case "CanHandInItemNode":
                    return handInItems.TryGetValue(input.handInItemId, out Map13RuntimeHandInItem handIn)
                        && progressionSave.CanHandInItem(handIn.Id, handIn.CanHandTimes);
                case "CheckMapEntityStateNode": return CheckStoryMapEntityState(input);
                case "PlayerOnMapConditionNode":
                    StoryBooleanFields playerMap = JsonUtility.FromJson<StoryBooleanFields>(input.sourceJson);
                    return battleController == null && IsPlayerInStoryMap(playerMap.MapClassId, playerMap.RegionId);
                case "PlayerOnSceneConditionNode":
                    StoryBooleanFields playerScene = JsonUtility.FromJson<StoryBooleanFields>(input.sourceJson);
                    return (mapClassId == 11 || mapClassId == 13 || mapClassId == 14) && session != null && battleController == null
                        && playerScene.SceneType == 3;
                case "ActiveGoddessConditionNode":
                    StoryBooleanFields activeGoddess = JsonUtility.FromJson<StoryBooleanFields>(input.sourceJson);
                    int targetGoddessMap = activeGoddess != null && activeGoddess.MapClassId > 0
                        ? activeGoddess.MapClassId : mapClassId;
                    return progressionSave?.Save?.World?.ActivatedWitches?.Any(value =>
                        value != null && value.MapClassId == targetGoddessMap) ?? false;
                case "CanBreakThroughRankConditionNode":
                    StoryBooleanFields rankBreak = JsonUtility.FromJson<StoryBooleanFields>(input.sourceJson);
                    return progression != null && progression.CanUpgradeSubRank(rankBreak?.SubRank ?? 0);
                case "CanRepaireFurnitureConditionNode":
                case "PublicBottomBarActiveConditionNode":
                    return false;
                case "FunctionLimitConditionNode":
                    return session != null && progressionSave != null;
                case "TabItemActiveConditionNode":
                case "IsUITabItemStateNode":
                    StoryBooleanFields tabFields = JsonUtility.FromJson<StoryBooleanFields>(input.sourceJson);
                    string tabKey = !string.IsNullOrEmpty(tabFields?.StoryUIKey) ? tabFields.StoryUIKey : tabFields?.StoryNodeKey;
                    GameObject tabObj = string.IsNullOrEmpty(tabKey) || hud?.ui == null ? null : hud.ui.Find("MainWindow", tabKey);
                    bool tabActive = tabObj != null && tabObj.activeInHierarchy;
                    return tabActive == ((tabFields?.IsOn ?? 1) != 0);
                case "WaitWindowOpenConditionNode":
                    StoryBooleanFields windowFields = JsonUtility.FromJson<StoryBooleanFields>(input.sourceJson);
                    string winPath = windowFields?.WindowPrefab?.mWindowPath;
                    return !string.IsNullOrEmpty(winPath) && IsStoryWindowOpen(winPath);
                case "MapRegionLeaveConditionNode":
                    StoryBooleanFields leaveFields = JsonUtility.FromJson<StoryBooleanFields>(input.sourceJson);
                    return storyAutoTriggerLastRegion == leaveFields.RegionId
                        && QueryStoryMapRegion(navigation.currentGrid) != leaveFields.RegionId;
                case "AllNoTipWinClosedConditionNode":
                    // The offline HUD has no server tip-window queue; once the
                    // current story callback is running this condition is met.
                    return true;
                case "IsPlayerHasFollowerIdsNode":
                    int[] followerIds = JsonUtility.FromJson<StoryFollowerFields>(input.sourceJson)?.FollowerClassId;
                    if (followerIds == null)
                        throw new InvalidDataException("Official Map13 follower condition has no class ID list.");
                    return followerIds.All(progressionSave.Save.Player.NpcFollowerClassIds.Contains);
                case "CompareNode":
                    Map10RuntimeStoryNode origin = FindStoryNode(story, StoryNext(input, "Origin"));
                    long current = Convert.ToInt64(EvaluateStoryValue(story, origin, depth + 1), CultureInfo.InvariantCulture);
                    long target = input.compareTargetInt;
                    switch (input.compareOption)
                    {
                        case 0: return current == target;
                        case 1: return current != target;
                        case 2: return current > target;
                        case 3: return current < target;
                        case 4: return current >= target;
                        case 5: return current <= target;
                        default: throw new InvalidDataException("Unsupported official story comparison option: " + input.compareOption);
                    }
                default: throw new InvalidDataException("Unsupported official story condition: " + input.type);
            }
        }

        public static bool OfficialStoryAll(IEnumerable<bool> values)
        {
            if (values == null) return false;
            bool found = false;
            foreach (bool value in values)
            {
                found = true;
                if (!value) return false;
            }
            return found;
        }

        public static bool OfficialStoryAny(IEnumerable<bool> values) => values != null && values.Any(value => value);

        public static bool OfficialStoryProfessionMatches(int currentProfession, int targetProfession) =>
            currentProfession > 0 && targetProfession > 0 && currentProfession == targetProfession;

        private object EvaluateStoryValue(Map10RuntimeStory story, Map10RuntimeStoryNode node, int depth = 0)
        {
            if (node == null || depth > 64) throw new InvalidDataException("Invalid official story value graph.");
            switch (node.type)
            {
                case "QueryItemCountNode": return StoryItemCount(StoryFields(node).ItemId);
                case "QueryStoryCountNode": return GetStoryPlayCount(node.storyName);
                case "GetMapWitchExploreInfoNode": return progressionSave.ActiveWitchCount;
                case "QueryPlayerLevelNode": return progressionSave.Save.Player.Level;
                case "GetStoryPropertyNode":
                    string propertyName = JsonUtility.FromJson<StoryPropertyNameFields>(node.sourceJson)?.mName;
                    if (storyProperties.TryGetValue(story.key, out Dictionary<string, string> properties)
                        && properties.TryGetValue(propertyName ?? string.Empty, out string propertyValue))
                        return propertyValue;
                    return null;
                case "GetEntityPosNode":
                case "GetPosAroundStoryObjectNode": return ResolveStoryPositionNode(node);
                case "GetPosAroundWorldCamera":
                    StorySpatialNodeFields cameraFields = StorySpatialFields(node);
                    Vector3 cameraPosition = nativeWorldCamera != null ? nativeWorldCamera.CameraControlBrain.GetViewPos()
                        : storyCameraActive ? storyCameraTarget : avatar.transform.position;
                    return StoryGridPosition(cameraPosition) + cameraFields.Offset;
                case "GetNearestEntityNode":
                case "GetEntityNode": return ResolveStoryEntityReference(story, node);
                case "GetChangeProfessionNode":
                    return new[] { progressionSave.Save.Player.Wardrobe == null
                        ? 0 : progressionSave.Save.Player.Wardrobe.Profession };
                case "GetListItemNode":
                    int listInput = StoryNext(node, "ValueIn");
                    object listValue = listInput > 0
                        ? EvaluateStoryValue(story, FindStoryNode(story, listInput), depth + 1) : null;
                    int listIndex = JsonUtility.FromJson<StoryListValueFields>(node.sourceJson)?.Index ?? 0;
                    if (listValue is int[] intList && listIndex >= 0 && listIndex < intList.Length)
                        return intList[listIndex];
                    return 0;
                case "ProfessionToOptionNode":
                case "FreeProfessionToOptionNode":
                    return JsonUtility.FromJson<StoryListValueFields>(node.sourceJson)?.Options
                        ?? Array.Empty<int>();
                case "MapPositionChangeTypeNode":
                    StoryValueFields transfer = StoryFields(node);
                    if (transfer.TransferType != 1)
                        throw new InvalidDataException("Unsupported official story position transfer: " + transfer.TransferType);
                    Map10RuntimeStoryNode vectorInput = FindStoryNode(story, StoryNext(node, "VectorPosIn"));
                    if (vectorInput == null) throw new InvalidDataException("Official story grid conversion has no vector input.");
                    Vector2 vector = (Vector2)EvaluateStoryValue(story, vectorInput, depth + 1);
                    return ConvertStoryVectorPositionToGrid(vector);
                case "ClickMapPosInLogicNode":
                    return ResolveStoryMapPosition(story, node, "mTargetPos");
                case "StringFormatNode":
                    StorySerializableValue[] parameters = StoryFields(node).Params ?? Array.Empty<StorySerializableValue>();
                    return parameters.Select((value, index) =>
                    {
                        int target = StoryNext(node, "Params " + index);
                        return target > 0 ? EvaluateStoryValue(story, FindStoryNode(story, target), depth + 1)
                            : StoryConstant(value);
                    }).ToArray();
                default: throw new InvalidDataException("Unsupported official story value: " + node.type);
            }
        }

        [Serializable] private sealed class StoryPropertyNameFields { public string mName; }

        [Serializable]
        private sealed class StoryProfessionRankFields
        {
            public StoryPropertyNameFields RankProperty;
        }

        [Serializable]
        private sealed class StoryListValueFields
        {
            public int Index;
            public int[] Options;
        }

        private static object StoryConstant(StorySerializableValue value)
        {
            // Common.SerializableObj.ValueType stores the original primitive tag.
            switch (value.mValueType)
            {
                case 0: return value.mInt;
                case 1: return value.mLong;
                case 2: return value.mFloat;
                case 3: return value.mDouble;
                case 4: return value.mBool != 0;
                case 5: return value.mString;
                default: throw new InvalidDataException("Unsupported official story parameter type: " + value.mValueType);
            }
        }

        private string FormatStoryOption(Map10RuntimeStoryNode node, int index, string text)
        {
            int target = StoryNext(node, "OptionParams " + index);
            if (target <= 0) return text;
            object[] parameters = EvaluateStoryValue(activeStory, FindStoryNode(activeStory, target)) as object[];
            if (parameters == null) throw new InvalidDataException("Official story option parameters are invalid.");
            return string.Format(CultureInfo.InvariantCulture, text, parameters);
        }

        private Dictionary<int, string> ResolveStoryDialogOverrides(Map10RuntimeStory story, Map10RuntimeStoryNode node)
        {
            var result = new Dictionary<int, string>();
            if (node == null) return result;
            int target = StoryNext(node, "DialogItems");
            if (target <= 0) return result;
            Map10RuntimeStoryNode merge = FindStoryNode(story, target);
            if (merge == null || merge.type != "DialogItemMergeNode")
                throw new InvalidDataException("Unsupported official dialog item provider.");
            foreach (Map10RuntimeStoryConnection connection in merge.ports.First(value => value.name == "DialogItems").connections)
            {
                Map10RuntimeStoryNode item = FindStoryNode(story, connection.nodeId);
                if (item == null || item.type != "DialogItemNode")
                    throw new InvalidDataException("Unsupported official dialog item input.");
                StoryDialogFields fields = JsonUtility.FromJson<StoryDialogFields>(item.sourceJson);
                Map10RuntimeDialogueLine line = story.dialogueGroups.First(value => value.Id == fields.DialogId)
                    .Lines.FirstOrDefault(value => value.Order == fields.Order);
                if (line == null) continue;
                // DialogItemNode reads dynamic Params ports; the serialized
                // string list supplies the number of arguments.
                int count = item.ports.Count(value => value.name.StartsWith("Params ", StringComparison.Ordinal));
                object[] parameters = Enumerable.Range(0, count).Select(index =>
                {
                    int source = StoryNext(item, "Params " + index);
                    return source > 0 ? EvaluateStoryValue(story, FindStoryNode(story, source)) : null;
                }).ToArray();
                result[fields.Order] = string.Format(CultureInfo.InvariantCulture, line.Text, parameters);
            }
            return result;
        }
    }
}
