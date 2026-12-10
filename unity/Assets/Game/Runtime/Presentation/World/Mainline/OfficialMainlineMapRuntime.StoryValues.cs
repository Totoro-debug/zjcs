using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using UnityEngine;
using Newtonsoft.Json.Linq;
using Zjcs.Offline.Equipment;
using Zjcs.Offline.HomePlayerHealthUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.Skills;
using Zjcs.Offline.World;
using Zjcs.Official.HomePlayerHealthRules;
using Zjcs.Official.World.NativeLabelUI;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private Dictionary<int, string> dialogueOverrides;
        private MainlineRegionGridData map14StoryRegionLabels;
        private bool dialogueVoiceSuppressed;
        private HomeCureItemQuery cureItemQuery;
        private Zjcs.Offline.World.NativeMap14SharedEntities.NativeStoryComparison nativeStoryComparison;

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
            public int ClassId, Register, IsOpened, IsActive, SkillPlanIndex, SkillType, OnlyEmptyPos, OnlySlotEmpty;
            public int[] EquipPos, SkillTypes;
            public string Tag, StoryUIKey, StoryNodeKey, Key, StoryGOKey;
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
                    if ((mapClassId != 10 && mapClassId != 11 && mapClassId != 13 && mapClassId != 16) || playerConditionEvaluator == null)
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
                    string[] skillTypeNames = paramObj["SkillTypes"] is JArray skillTypesArray
                        ? skillTypesArray.Select(token => (string)token).ToArray()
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
                        Percent = (float?)paramObj["Percent"] ?? 0f,
                        Op = (string)paramObj["Op"],
                        StoryKey = (string)paramObj["StoryKey"],
                        Status = (string)paramObj["Status"],
                        Tag = (string)paramObj["Tag"],
                        SubRank = (string)paramObj["SubRank"],
                        ItemType = (string)paramObj["ItemType"],
                        SkillTypes = skillTypeNames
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
                    return IsStoryEntityInState(input);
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
                case "EnterMapRegionConditionNode":
                    return IsStoryRegionEntryMet(input);
                case "PlayerOnMapConditionNode":
                    StoryBooleanFields playerMap = JsonUtility.FromJson<StoryBooleanFields>(input.sourceJson);
                    return battleController == null && IsPlayerInStoryMap(playerMap.MapClassId, playerMap.RegionId);
                case "PlayerOnSceneConditionNode":
                    StoryBooleanFields playerScene = JsonUtility.FromJson<StoryBooleanFields>(input.sourceJson);
                    return (mapClassId == 10 || mapClassId == 11 || mapClassId == 13 || mapClassId == 14) && session != null && battleController == null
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
                case "WaitNotInBattleConditionNode":
                    return session != null && battleController == null;
                case "TaskStateConditionNode":
                    StoryBooleanFields taskFields = JsonUtility.FromJson<StoryBooleanFields>(input.sourceJson);
                    return progressionSave != null && taskFields != null
                        && progressionSave.GetMainlineTaskState(taskFields.ClassId, out OfflineMainlineTaskState taskState).Status == ProgressionResultStatus.Ready
                        && (int)taskState == taskFields.State;
                case "NodeRegisterConditionNode":
                    StoryBooleanFields registerFields = JsonUtility.FromJson<StoryBooleanFields>(input.sourceJson);
                    bool registered = !string.IsNullOrEmpty(registerFields?.Key) && storyUiNodes?.GetNode(registerFields.Key) != null;
                    return registered == ((registerFields?.Register ?? 1) != 0);
                case "IsStoryGoActiveNode":
                    StoryBooleanFields goFields = JsonUtility.FromJson<StoryBooleanFields>(input.sourceJson);
                    GameObject goNode = string.IsNullOrEmpty(goFields?.StoryGOKey) ? null : storyUiNodes?.GetNode(goFields.StoryGOKey);
                    return goNode != null && goNode.activeSelf == ((goFields?.IsActive ?? 0) != 0);
                case "QueryWindowStateNode":
                    StoryBooleanFields queryWinFields = JsonUtility.FromJson<StoryBooleanFields>(input.sourceJson);
                    string queryWinPath = queryWinFields?.WindowPrefab?.mWindowPath;
                    bool winOpen = !string.IsNullOrEmpty(queryWinPath) && IsStoryWindowOpen(queryWinPath);
                    return winOpen == ((queryWinFields?.IsOpened ?? 1) != 0);
                case "HasCureItemNode":
                    if (cureItemQuery == null)
                        cureItemQuery = new HomeCureItemQuery(OfflineHomePlayerHealthConfiguration.LoadDefault().cooking, StoryItemCount);
                    return cureItemQuery.HasCureItem();
                case "EquipPosCanWearConditionNode":
                    return CanStoryEquipPosWear(JsonUtility.FromJson<StoryBooleanFields>(input.sourceJson));
                case "HasEmptySkillSlotNode":
                case "HasNoWearSkillNode":
                case "HasNoWearSkillConditionNode":
                    return EvaluateStorySkillSlotCondition(input.type, input.sourceJson);
                case "EquipSkillCanUpgradeConditionNode":
                    return CanStoryUpgradeEquippedSkill(input.sourceJson);
                case "CanRepaireFurnitureConditionNode":
                case "WaitHangUpUnlockMetConditionNode":
                    return false;
                case "PublicBottomBarActiveConditionNode":
                    return Zjcs.Official.HomeHudUI.PublicBottomBar.Instance
                        && Zjcs.Official.HomeHudUI.PublicBottomBar.Instance.IsShow;
                case "FunctionLimitConditionNode":
                    return session != null && progressionSave != null;
                case "TabItemActiveConditionNode":
                case "IsUITabItemStateNode":
                    return IsStoryTabInState(story, input, depth);
                case "WaitWindowOpenConditionNode":
                    StoryBooleanFields windowFields = JsonUtility.FromJson<StoryBooleanFields>(input.sourceJson);
                    string winPath = windowFields?.WindowPrefab?.mWindowPath;
                    return !string.IsNullOrEmpty(winPath) && IsStoryWindowOpen(winPath);
                case "MapRegionLeaveConditionNode":
                    StoryBooleanFields leaveFields = JsonUtility.FromJson<StoryBooleanFields>(input.sourceJson);
                    return storyAutoTriggerLastRegion == leaveFields.RegionId
                        && QueryStoryMapRegion(navigation.currentGrid) != leaveFields.RegionId;
                case "AllNoTipWinClosedConditionNode":
                    return AreStoryWindowsClosed();
                case "IsPlayerHasFollowerIdsNode":
                    int[] followerIds = JsonUtility.FromJson<StoryFollowerFields>(input.sourceJson)?.FollowerClassId;
                    if (followerIds == null)
                        throw new InvalidDataException("Official Map13 follower condition has no class ID list.");
                    return followerIds.All(progressionSave.Save.Player.NpcFollowerClassIds.Contains);
                case "CompareNode":
                    if (mainlineSharedWorld?.IsLoaded != true)
                        throw new InvalidOperationException("Original story comparison requires its loaded shared world.");
                    nativeStoryComparison ??= new Zjcs.Offline.World.NativeMap14SharedEntities.NativeStoryComparison(mainlineSharedWorld.Assemblies);
                    var comparison = JObject.Parse(input.sourceJson);
                    object Operand(string port) {
                        int id = StoryNext(input, port);
                        object connected = id > 0 ? EvaluateStoryValue(story, FindStoryNode(story, id), depth + 1) : null;
                        return connected ?? comparison[port]?.ToObject(nativeStoryComparison.ValueType);
                    }
                    return nativeStoryComparison.Evaluate(Operand("Origin"), Operand("Target"), (int)comparison["Option"]);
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

        private bool CanStoryEquipPosWear(StoryBooleanFields fields)
        {
            if (fields?.EquipPos == null || fields.EquipPos.Length == 0
                || progression?.EquipmentCatalog == null || progressionSave?.Save?.Player?.Equipment == null)
                return false;
            OfflineEquipmentProfile equipment = progressionSave.Save.Player.Equipment;
            foreach (int position in fields.EquipPos)
            {
                if (fields.OnlyEmptyPos != 0
                    && OfflineEquipmentOperations.EquippedItemIdAtPosition(equipment, position) != 0)
                    continue;
                if (equipment.Instances.Any(inst => inst != null
                    && OfflineEquipmentOperations.PositionForItem(progression.EquipmentCatalog, inst.ItemId) == position))
                    return true;
            }
            return false;
        }

        private static int[] ReadStorySkillTypes(JObject fields)
        {
            if (fields == null) return Array.Empty<int>();
            if (fields["SkillTypes"] is JArray typesArr) return typesArr.Select(token => (int)token).ToArray();
            if (fields["SkillType"] is JArray typeArr) return typeArr.Select(token => (int)token).ToArray();
            return fields["SkillType"] != null ? new[] { (int)fields["SkillType"] } : Array.Empty<int>();
        }

        private static int[] StoryWornSkillPlanSlots(OfflineSkillProfile skills, int planIndex, int skillType)
        {
            if (skills?.Plans == null || planIndex < 0 || planIndex >= skills.Plans.Length || skills.Plans[planIndex] == null) return null;
            return skillType == 100 ? skills.Plans[planIndex].ActiveSkills
                : skillType == 101 ? skills.Plans[planIndex].PassiveSkills : null;
        }

        private bool EvaluateStorySkillSlotCondition(string nodeType, string sourceJson)
        {
            OfflineSkillProfile skills = progressionSave?.Save?.Player?.Skills;
            if (skills == null || progression?.Catalog == null) return false;
            JObject fields = string.IsNullOrWhiteSpace(sourceJson) ? new JObject() : JObject.Parse(sourceJson);
            int planIndex = (int?)fields["SkillPlanIndex"] ?? 0;
            bool onlyEmpty = ((int?)fields["OnlySlotEmpty"] ?? 0) != 0;
            int[] types = ReadStorySkillTypes(fields);
            if (nodeType == "HasNoWearSkillConditionNode" && types.Any(type => type != 100 && type != 101)) return false;
            bool result = false;
            foreach (int skillType in types)
            {
                int[] worn = StoryWornSkillPlanSlots(skills, planIndex, skillType);
                if (worn == null) continue;
                bool hasEmpty = worn.Any(id => id == 0);
                if (nodeType == "HasEmptySkillSlotNode")
                {
                    if (hasEmpty) return true;
                    continue;
                }
                if (onlyEmpty && !hasEmpty) continue;
                bool hasAvailable = skills.Skills.Any(skill => skill != null && !worn.Contains(skill.ClassId)
                    && progression.Catalog.ItemType(skill.ClassId) == skillType
                    && OfflineSkillProgression.IsAvailableFor(progression.SkillDefinition(skill.ClassId), progression.SkillContext()));
                result |= hasAvailable;
            }
            return result;
        }

        private bool CanStoryUpgradeEquippedSkill(string sourceJson)
        {
            OfflineSkillProfile skills = progressionSave?.Save?.Player?.Skills;
            if (skills == null || progression?.SkillProgression == null) return false;
            OfflineSkillPlayerContext context = progression.SkillContext();
            // Original CheckIsMet uses HasSkillSlotCanLevelUp, which checks
            // every configured slot, including empty slots, without plan filters.
            foreach (int skillType in new[] { 100, 101 })
            {
                int slots = (skillType == 100 ? skills.ActiveSlotLevels : skills.PassiveSlotLevels)?.Length ?? 0;
                for (int slot = 0; slot < slots; slot++)
                {
                    if (progression.SkillProgression.UpgradeSlot(skills.Clone(), context, skillType, slot).Code == OfflineSkillResultCode.Applied)
                        return true;
                }
            }
            return false;
        }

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
