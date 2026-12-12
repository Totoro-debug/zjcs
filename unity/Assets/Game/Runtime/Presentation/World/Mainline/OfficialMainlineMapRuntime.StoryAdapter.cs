using System;
using Zjcs.Offline.Story;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using Zjcs.Offline.Equipment;
using UnityEngine;
using Newtonsoft.Json.Linq;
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
        private StoryTransition<Map10RuntimeStory> ExecuteStoryNode(Map10RuntimeStory graph,
            Map10RuntimeStoryNode node, Action<int> resume)
        {
            activeStory = graph;
            Action<int> continuation = resume;
            storyResume = target =>
            {
                try { continuation(target); }
                catch (Exception error) { HandleStoryError(error); }
            };
            // Native callbacks and waits retain this node's single-use continuation.
            resume = storyResume;
            int nodeId;
            switch (node.type)
            {
                case "StartStoryNode":
                    if (nativeWorldCamera != null && graph.key == activeStoryRootKey)
                    {
                        SetNativeStoryCamera(StoryCameraFlag(node, "InStoryMode"), true);
                        if (hud.ui.NativeWindows == null) SetStoryWorldUiHidden(StoryCameraFlag(node, "HideMainUI"));
                    }
                    if (graph.key == activeStoryRootKey) ApplyNativeStoryStartUi(node);
                    nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "WaitStartStoryNode":
                case "FinishStoryConditionNode":
                    nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "WaitAllNoTipWindowClosedNode":
                    StartStoryAllWindowsWait(node);
                    return StoryTransition<Map10RuntimeStory>.Wait;
                case "WaitMapInitedNode":
                    // Begin finishes map/view binding before story input is
                    // enabled, so the original Initialized wait is satisfied.
                    if (session == null || entityView == null || avatar == null)
                        throw new InvalidOperationException("Official story started before map initialization.");
                    nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "PlayerConditionNode":
                case "PlayerOnMapConditionNode":
                case "PlayerOnSceneConditionNode":
                case "WaitMapEntityInStateConditionNode":
                case "AllNoTipWinClosedConditionNode":
                    StartStoryWait(ContinueStoryWhenBooleanCondition(activeStory, node,
                        StoryNext(node, "Output") != 0 ? StoryNext(node, "Output") : StoryNext(node, "Exit")));
                    return StoryTransition<Map10RuntimeStory>.Wait;
                case "WorldStopMoveNode":
                    navigation.StopMovement();
                    if (mapClassId == 13) navigation.LockPlayerMovementForStory();
                    nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "FinishStoryNode":
                    return StoryTransition<Map10RuntimeStory>.Finish;
                case "SetStoryStateNode":
                    SetStoryStatus(node.storyName, node.storyStatus);
                    nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "SetTriggerNode":
                    StoryTriggerFields setTrigger = JsonUtility.FromJson<StoryTriggerFields>(node.sourceJson);
                    if (mapClassId != 13 || setTrigger == null || string.IsNullOrWhiteSpace(setTrigger.Key)
                        || node.ports?.Any(port => port.name == "Key" && port.connections?.Length > 0) == true)
                        throw new InvalidDataException("Unsupported official story trigger input in Map" + mapClassId + ".");
                    if (!storyBlackboards.TryGetValue(activeStory.key, out HashSet<string> triggerKeys))
                        storyBlackboards.Add(activeStory.key, triggerKeys = new HashSet<string>(StringComparer.Ordinal));
                    OfficialStoryTriggerSet(triggerKeys, setTrigger.Key);
                    nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "GetFixAwardNode":
                    if (TryGrantFixedStoryReward(node.awardId, out string rewardNotice))
                    {
                        hud.ShowOfficialNotice(rewardNotice);
                        nodeId = StoryNext(node, "Exit");
                    }
                    else
                    {
                        nodeId = StoryNext(node, "FailExit");
                    }
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "DialogNode":
                    ApplyNativeStoryDialogUi(node, true);
                    PlayStory(activeStory.key, node.dialogId, () =>
                    {
                        ApplyNativeStoryDialogUi(node, false);
                        resume(StoryNext(node, "Exit"));
                    }, node);
                    return StoryTransition<Map10RuntimeStory>.Wait;
                case "OptionDialogNode":
                    ApplyNativeStoryDialogUi(node, true);
                    PlayStory(activeStory.key, node.dialogId, () =>
                        ShowStoryOptions(activeStory.key, node, index =>
                        {
                            ApplyNativeStoryDialogUi(node, false);
                            resume(StoryNext(node, "Options " + index)
                                is int target && target > 0 ? target : StoryNext(node, "Exit"));
                        }), node);
                    return StoryTransition<Map10RuntimeStory>.Wait;
                case "IfNode":
                    nodeId = StoryNext(node, EvaluateStoryIf(activeStory, node) ? "True" : "False");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "SelectorNode":
                    nodeId = SelectStoryBranch(activeStory, node);
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "SwitchNode":
                    nodeId = SelectStorySwitch(node, StorySwitchValue(activeStory, node));
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "GetMapWitchExploreInfoNode":
                    // The confirmed local query reads the durable activation ledger
                    // used by EvaluateStoryValue for this node's ActiveCount output.
                    nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "ClickMapPosInLogicNode":
                    MapGridPoint clickTarget = ResolveStoryMapPosition(activeStory, node, "mTargetPos");
                    if (CanStoryClickGrid(clickTarget)) navigation.ClickLogicalGrid(clickTarget);
                    nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "ClickMapPosNode":
                    StartStoryWait(WaitForStoryMapClick(activeStory, node));
                    return StoryTransition<Map10RuntimeStory>.Wait;
                case "WaitPlayerArriveMapPosAroundNode":
                    MapGridPoint waitTarget = ResolveStoryMapPosition(activeStory, node, "mTargetPos");
                    int waitDistance = OfficialStoryArrivalDistance(
                        JsonUtility.FromJson<StoryMapPositionFields>(node.sourceJson).mDistance);
                    StartStoryWait(ContinueStoryWhenPlayerArrives(waitTarget, waitDistance, StoryNext(node, "Exit")));
                    return StoryTransition<Map10RuntimeStory>.Wait;
                case "WaitEnterGameNode":
                case "WaitPlayerMoveStateNode":
                    StartStoryStateWait(node);
                    return StoryTransition<Map10RuntimeStory>.Wait;
                case "EnterMapRegionConditionNode":
                    StoryEnterRegionFields enterRegion = JsonUtility.FromJson<StoryEnterRegionFields>(node.sourceJson);
                    if (enterRegion == null || enterRegion.MapClassId != mapClassId
                        || enterRegion.RegionStatus != 0 || enterRegion.RegionId < -1)
                        throw new InvalidDataException("Unsupported official story region-entry condition in Map" + mapClassId + ".");
                    StartStoryWait(ContinueStoryWhenEnteringRegion(enterRegion,
                        StoryNext(node, "Exit")));
                    return StoryTransition<Map10RuntimeStory>.Wait;
                case "MapRegionLeaveConditionNode":
                    StoryLeaveRegionFields leaveRegion = JsonUtility.FromJson<StoryLeaveRegionFields>(node.sourceJson);
                    if (leaveRegion == null || leaveRegion.MapClassId != mapClassId
                        || leaveRegion.RegionId < -1)
                        throw new InvalidDataException("Unsupported official story region-leave condition in Map" + mapClassId + ".");
                    StartStoryWait(ContinueStoryWhenLeavingRegion(leaveRegion,
                        StoryNext(node, "Output")));
                    return StoryTransition<Map10RuntimeStory>.Wait;
                case "WaitNearEntConditionNode":
                    StoryNearEntityFields nearEntity = JsonUtility.FromJson<StoryNearEntityFields>(node.sourceJson);
                    if (nearEntity == null || nearEntity.MapClassId != mapClassId
                        || nearEntity.IsUseClassId != 1 || nearEntity.EntClassId <= 0)
                        throw new InvalidDataException("Unsupported official story entity proximity condition in Map" + mapClassId + ".");
                    StartStoryWait(ContinueStoryWhenNearEntity(nearEntity,
                        StoryNext(node, "Output")));
                    return StoryTransition<Map10RuntimeStory>.Wait;
                case "ClickMapEntityNode":
                    StartStoryWait(WaitForStoryEntityClick(activeStory, node));
                    return StoryTransition<Map10RuntimeStory>.Wait;
                case "ClickMapEntityInLogicNode":
                    Map10RuntimeEntity logicEntity = ResolveStoryEntityPort(activeStory, node, "mMyEntity");
                    StoryValueFields clickFields = StoryFields(node);
                    if (clickFields.IsSkipStageOperation != 0)
                    {
                        if (clickFields.mNeedWaitLogicComplete != 0)
                        {
                            StartStoryWait(ContinueStoryAfterLogicalStage(logicEntity, StoryNext(node, "Exit")));
                            return StoryTransition<Map10RuntimeStory>.Wait;
                        }
                        StartEntityStage(logicEntity, null);
                        return StoryTransition<Map10RuntimeStory>.Next(StoryNext(node, "Exit"));
                    }
                    navigation.StartMovement(logicEntity.Grid, logicEntity);
                    if (clickFields.mNeedWaitLogicComplete != 0)
                    {
                        StartStoryWait(ContinueStoryAfterNavigation(StoryNext(node, "Exit")));
                        return StoryTransition<Map10RuntimeStory>.Wait;
                    }
                    nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "MapEntityMoveInteractionNode":
                    Map10RuntimeEntity operateEntity = ResolveStoryEntityPort(activeStory, node, "OperateEntity");
                    Map10RuntimeEntity interactEntity = ResolveStoryEntityPort(activeStory, node, "InteractEntity");
                    if (operateEntity.PlacementId == StoryPlayerPlacementId)
                    {
                        string parentStory = activeStoryRootKey;
                        navigation.StartStoryInteraction(interactEntity, () =>
                        {
                            // An interaction can open a nested official story. In that
                            // case the nested graph owns continuation; otherwise the
                            // current graph advances after the local interaction.
                            if (storyRunning && string.Equals(activeStoryRootKey, parentStory,
                                StringComparison.Ordinal))
                                resume(StoryNext(node, "Exit"));
                        });
                        return StoryTransition<Map10RuntimeStory>.Wait;
                    }
                    StartStoryWait(MoveStoryMapEntity(operateEntity, interactEntity, node.moveSpeed,
                        StoryNext(node, "Exit")));
                    return StoryTransition<Map10RuntimeStory>.Wait;
                case "HandInItemNode":
                    RunHandInItemNode(node);
                    return StoryTransition<Map10RuntimeStory>.Wait;
                case "StoryStartStageNode":
                    StartMap14StoryStage(node);
                    return StoryTransition<Map10RuntimeStory>.Wait;
                case "OpenMapNationShopPanelNode":
                    if (mapClassId != 13 || storyContextEntity == null || storyContextEntity.EntityClassId != 8438)
                        throw new InvalidDataException("Unsupported official nation-shop panel in Map" + mapClassId + ".");
                    OpenMap13NationShop(() => resume(StoryNext(node, "Exit")));
                    return StoryTransition<Map10RuntimeStory>.Wait;
                case "PlayerActiveMapNode":
                    int activeMapClassId = JsonUtility.FromJson<StoryMapActivationFields>(node.sourceJson)?.MapClassId ?? 0;
                    if (activeMapClassId <= 0)
                        throw new InvalidDataException("Official story map activation target is invalid: " + activeStory.key);
                    ProgressionResult activation = progressionSave.ApplyMapActivationResult(activeMapClassId, true,
                        "story:" + activeStoryRootKey + ":node:" + node.id + ":active-map:" + activeMapClassId);
                    if (activation.Status == ProgressionResultStatus.InvalidState)
                        throw new InvalidOperationException(activation.Message);
                    nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "PlayerWorldAloneAppearNode":
                    int aloneWorldClassId = JsonUtility.FromJson<StoryAloneWorldFields>(node.sourceJson)?.MapAloneWorldClassId ?? 0;
                    if (aloneWorldClassId <= 0)
                        throw new InvalidDataException("Official story alone-world target is invalid: " + activeStory.key);
                    ProgressionResult aloneWorld = progressionSave.MarkWorldAloneAppeared(aloneWorldClassId,
                        DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
                        "story:" + activeStoryRootKey + ":node:" + node.id + ":alone-world:" + aloneWorldClassId);
                    if (aloneWorld.Status == ProgressionResultStatus.InvalidState)
                        throw new InvalidOperationException(aloneWorld.Message);
                    if (!localSave.aloneWorldClassIds.Contains(aloneWorldClassId))
                    {
                        localSave.aloneWorldClassIds = localSave.aloneWorldClassIds.Concat(new[] { aloneWorldClassId })
                            .Distinct().OrderBy(value => value).ToArray();
                        SaveLocalProgress();
                    }
                    nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "SetMapLogicEntityInteractionRangeOverrideByCharacterNode":
                    ApplyStoryInteractionRangeOverride(node);
                    nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "AddNpcFollowerNode":
                    StoryFollowerFields followerAdd = JsonUtility.FromJson<StoryFollowerFields>(node.sourceJson);
                    SetNpcFollowers(localSaveFollowerClassIds.Concat(followerAdd?.NpcClassIds ?? Array.Empty<int>()));
                    nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "RemovePlayerNpcFollowerAllNode":
                    SetNpcFollowers(Array.Empty<int>());
                    nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "WaitWindowOpenedNode":
                    if (activeStory.key == "WitchStory2" && storyContextEntity != null
                        && storyContextEntity.EntityClassId == 6620)
                    {
                        statues.WaitForWitchPreviewOpen(() => resume(StoryNext(node, "Exit")));
                        return StoryTransition<Map10RuntimeStory>.Wait;
                    }
                    StoryWindowFields waitOpenWindowFields = JsonUtility.FromJson<StoryWindowFields>(node.sourceJson);
                    if (waitOpenWindowFields?.WindowPrefab?.mWindowPath == "Award/AwardPanel")
                    {
                        nodeId = StoryNext(node, "Exit");
                        return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                    }
                    StartStoryWindowWait(node, true);
                    return StoryTransition<Map10RuntimeStory>.Wait;
                case "WaitWindowClosedNode":
                    if (activeStory.key == "WitchStory2" && storyContextEntity != null
                        && storyContextEntity.EntityClassId == 6620)
                    {
                        statues.WaitForWitchPreviewClose(() => resume(StoryNext(node, "Exit")));
                        return StoryTransition<Map10RuntimeStory>.Wait;
                    }
                    StartStoryWindowWait(node, false);
                    return StoryTransition<Map10RuntimeStory>.Wait;
                case "ActivityPuzzleCompleteNode":
                    // This node queries the separate timed puzzle activity,
                    // not a mainline map lock. No such activity is active here.
                    nodeId = StoryNext(node, "NotComplete");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "GoToNode":
                    StoryValueFields jump = StoryFields(node);
                    nodeId = jump.GoByNodeId != 0 ? jump.GoByNodeId : jump.GotoId != 0
                        ? jump.GotoId : int.TryParse(jump.GoTo, out int targetNode) ? targetNode : StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "InitiatorActionNode":
                    bool success = puzzleModule.ProcessPuzzleTerminalAction(StoryFields(node).ActionType);
                    nodeId = StoryNext(node, success ? "Success" : "Failure");
                    if (nodeId == 0) nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "ItemQuikBuyNode":
                    hud.RunStoryQuickBuy(node);
                    return StoryTransition<Map10RuntimeStory>.Wait;
                case "ClickBtnNode":
                case "ClickLoopListItemNode":
                    StartStoryButtonWait(node);
                    return StoryTransition<Map10RuntimeStory>.Wait;
                case "WaitStoryUIActiveNode":
                    var uiFields = JsonUtility.FromJson<StoryUiFields>(node.sourceJson);
                    StartStoryWait(ContinueStoryAfterUi(StoryUi.WaitActive(uiFields.StoryUIKey, uiFields.Active != 0), node));
                    return StoryTransition<Map10RuntimeStory>.Wait;
                case "WaitPublicBottomBarActiveNode":
                    StartStoryBottomBarWait(node);
                    return StoryTransition<Map10RuntimeStory>.Wait;
                case "WaitTabItemStateNode":
                    var tabFields = JsonUtility.FromJson<StoryUiFields>(node.sourceJson);
                    StartStoryWait(ContinueStoryAfterUi(StoryUi.WaitTab(tabFields.StoryUIKey, tabFields.IsOn != 0), node));
                    return StoryTransition<Map10RuntimeStory>.Wait;
                case "ShowFullMaskNode":
                    StoryUi.ShowFullMask();
                    return StoryTransition<Map10RuntimeStory>.Next(StoryNext(node, "Exit"));
                case "HideFullMaskNode":
                    StoryUi.HideFullMask();
                    return StoryTransition<Map10RuntimeStory>.Next(StoryNext(node, "Exit"));
                case "PlayMaskNode":
                    var maskFields = JsonUtility.FromJson<StoryUiFields>(node.sourceJson);
                    StoryUi.PlayMask(maskFields.StoryUIKey, maskFields.MaskSetting?.ToMaskSetting());
                    return StoryTransition<Map10RuntimeStory>.Next(StoryNext(node, "Exit"));
                case "CameraDragNode":
                    if (nativeWorldCamera != null) SetNativeStoryCamera(!StoryCameraFlag(node, "CanDrag"));
                    nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "SetFreeCameraForcePosXNode":
                    nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "EntityPlayableSupporterViewNode":
                    RunStoryEntityPlayableSupporter(graph, node);
                    return StoryTransition<Map10RuntimeStory>.Next(StoryNext(node, "Exit"));
                case "CameraMoveNode":
                    StoryCameraMoveFields cameraMove = JsonUtility.FromJson<StoryCameraMoveFields>(node.sourceJson);
                    Vector2 cameraMoveTarget = cameraMove == null
                        ? new Vector2(node.moveTargetX, node.moveTargetY) : cameraMove.TargetPosition;
                    storyCameraTarget = StoryWorldPoint(cameraMoveTarget.x, cameraMoveTarget.y);
                    storyCameraSizeTarget = DefaultWorldCameraSize();
                    storyCameraActive = true;
                    StartStoryWait(ContinueStoryAfterDelay(cameraMove == null ? node.duration : cameraMove.Duration,
                        StoryNext(node, "Exit")));
                    return StoryTransition<Map10RuntimeStory>.Wait;
                case "PlayStoryTimelineNode":
                    StartStoryWait(RunStoryTimeline(node));
                    return StoryTransition<Map10RuntimeStory>.Wait;
                case "StoryInvokeNode":
                case "RegisterStoryPropertyNode":
                    nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "WaitGameResultNode":
                    StartStoryGameResult(node);
                    return StoryTransition<Map10RuntimeStory>.Wait;
                case "TalkOptionNode":
                case "ProfessionRoutineOption":
                case "ShowProfessionPromotionOption":
                    nodeId = StoryNext(node, "StaticSelect 0");
                    if (nodeId == 0) nodeId = StoryNext(node, "DynamicExit");
                    if (nodeId == 0) nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "OpenProfessionChangeWinNode":
                case "OpenProfessionPromotionWinNode":
                case "OpenFreeProfessionChangeNode":
                    // Profession windows are owned by the shared native ProfessionUI
                    // service. The offline story has no server callback, so continue
                    // through the corresponding local success/exit branch.
                    nodeId = StoryNext(node, "Success");
                    if (nodeId == 0) nodeId = StoryNext(node, "Exit");
                    if (nodeId == 0) nodeId = StoryNext(node, "DynamicExit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "WaitForSecondsNode":
                    StartStoryWait(ContinueStoryAfterDelay(node.seconds, StoryNext(node, "Exit")));
                    return StoryTransition<Map10RuntimeStory>.Wait;
                case "AddMapNpcAtPosNode":
                    if (mapClassId == 10 && node.entityClassId == 8417)
                    {
                        StartStoryWait(AddNativeStoryNpc(node, ResolveStorySpawnPosition(activeStory, node)));
                        return StoryTransition<Map10RuntimeStory>.Wait;
                    }
                    Vector2 npcPos = ResolveStorySpawnPosition(activeStory, node);
                    AddStoryEntity(node, npcPos);
                    nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "AddMapExclusiveNpcAtPosNode":
                    if (mapClassId == 10 && node.entityClassId == 8417)
                    {
                        StartStoryWait(AddNativeStoryNpc(node, ResolveStorySpawnPosition(activeStory, node)));
                        return StoryTransition<Map10RuntimeStory>.Wait;
                    }
                    AddStoryEntity(node, ResolveStorySpawnPosition(activeStory, node));
                    nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "AddMapExclusiveNpcAroundPlayerNode":
                    if (mapClassId == 10 && node.entityClassId == 8402)
                    {
                        StartStoryWait(AddNativeStoryNpcAroundPlayer(node));
                        return StoryTransition<Map10RuntimeStory>.Wait;
                    }
                    MapGridPoint nearPlayer = navigation.FindAdjacentStoryGrid();
                    AddStoryEntity(node, new Vector2(nearPlayer.X, nearPlayer.Y));
                    nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "RemoveMapExclusiveNpcNode":
                    var removals = JsonUtility.FromJson<StoryNpcRemovalFields>(node.sourceJson);
                    if (nativeStoryNpcs != null && removals?.RemoveEntities?.All(removal => removal.EntityClassId == 8417
                            || removal.EntityClassId == 8402) == true)
                    {
                        StartStoryWait(RemoveNativeExclusiveStoryNpcs(node));
                        return StoryTransition<Map10RuntimeStory>.Wait;
                    }
                    float maxRemovalWait = 0f;
                    bool hasPredefinedPlayable = false;
                    foreach (StoryNpcRemoval removal in removals?.RemoveEntities ?? Array.Empty<StoryNpcRemoval>())
                    {
                        int pType = removal?.StoryPlayableSelect?.Type ?? 0;
                        if (pType == 0) continue;
                        string key = removal.StoryPlayableSelect.PreDefineKey;
                        if (pType != 2 || string.IsNullOrWhiteSpace(key)
                            || !officialPlayables.TryGetValue(key, out Map10RuntimePlayable playable))
                            throw new InvalidDataException("Original NPC removal playable must be bound before this story can run.");
                        hasPredefinedPlayable = true;
                        maxRemovalWait = Mathf.Max(maxRemovalWait, playable.Duration);
                    }
                    if (hasPredefinedPlayable)
                    {
                        StartStoryWait(RemoveStoryEntitiesAfterPlayable(node.removeEntityClassIds,
                            removals.RemoveEntities, maxRemovalWait, StoryNext(node, "Exit")));
                        return StoryTransition<Map10RuntimeStory>.Wait;
                    }
                    RemoveStoryEntities(node.removeEntityClassIds);
                    nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "RemoveMapEntityNode":
                    if (nativeStoryNpcs != null && node.ports?.Where(port => port.name.StartsWith("Entitys", StringComparison.Ordinal))
                            .SelectMany(port => port.connections).Any(connection => storyEntities.TryGetValue(connection.nodeId, out var actor)
                                && nativeStoryNpcs.Owns(actor)) == true)
                    {
                        StartStoryWait(RemoveNativeStoryEntities(node));
                        return StoryTransition<Map10RuntimeStory>.Wait;
                    }
                    foreach (Map10RuntimeStoryPort port in (node.ports ?? Array.Empty<Map10RuntimeStoryPort>())
                        .Where(p => p != null && p.name != null && p.name.StartsWith("Entitys", StringComparison.Ordinal)))
                    {
                        foreach (Map10RuntimeStoryConnection conn in port.connections ?? Array.Empty<Map10RuntimeStoryConnection>())
                        {
                            if (storyEntities.TryGetValue(conn.nodeId, out GameObject targetEntity))
                            {
                                entityView.RemoveStoryEntity(targetEntity);
                                storyEntities.Remove(conn.nodeId);
                                storyEntityClasses.Remove(conn.nodeId);
                            }
                        }
                    }
                    nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "TeamInviteNPCNode":
                    JObject inviteJson = string.IsNullOrWhiteSpace(node.sourceJson) ? new JObject() : JObject.Parse(node.sourceJson);
                    int[] inviteIds = (inviteJson["mNpcClassIds"] as JArray)?.Select(v => (int)v).ToArray() ?? Array.Empty<int>();
                    if (inviteIds.Length > 0) SetNpcFollowers(localSaveFollowerClassIds.Concat(inviteIds).Distinct().ToArray());
                    nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "OpenWindowNode":
                    if (hud.ui.NativeWindows != null)
                    {
                        StartNativeStoryWindowOpen(node);
                        return StoryTransition<Map10RuntimeStory>.Wait;
                    }
                    StoryBooleanFields openWin = JsonUtility.FromJson<StoryBooleanFields>(node.sourceJson);
                    OpenStoryWindow(openWin?.WindowPrefab?.mWindowPath);
                    nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "CloseWindowNode":
                    StoryBooleanFields closeWin = JsonUtility.FromJson<StoryBooleanFields>(node.sourceJson);
                    CloseStoryWindow(closeWin?.WindowPrefab?.mWindowPath,
                        JsonUtility.FromJson<NativeStoryWindowFields>(node.sourceJson).Instant != 0);
                    nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "CloseAllWindowNode":
                    StoryBooleanFields closeAllWin = JsonUtility.FromJson<StoryBooleanFields>(node.sourceJson);
                    CloseAllStoryWindows(closeAllWin?.ExcludeWindowPrefab?.mWindowPath,
                        JsonUtility.FromJson<NativeStoryWindowFields>(node.sourceJson).Instant != 0);
                    nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "CheckBreakThroughRankNode":
                    StoryBooleanFields checkRank = JsonUtility.FromJson<StoryBooleanFields>(node.sourceJson);
                    bool canBreak = progression != null && progression.CanUpgradeSubRank(checkRank?.SubRank ?? 0);
                    int nextRankNode = StoryNext(node, canBreak ? "True" : "False");
                    return StoryTransition<Map10RuntimeStory>.Next(nextRankNode != 0 ? nextRankNode : StoryNext(node, "Exit"));
                case "ClickToggleNode":
                    if (node.endOnUnregister)
                    {
                        nodeId = StoryNext(node, "Exit");
                        return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                    }
                    goto case "ClickBtnNode";
                case "GuideClickNode":
                    if (node.endOnUnregister)
                    {
                        nodeId = StoryNext(node, "Exit");
                        return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                    }
                    nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "WaitMapIsFront":
                    StartStoryMapFrontWait(node);
                    return StoryTransition<Map10RuntimeStory>.Wait;
                case "GuideDragCameraNode":
                    StartStoryWait(ContinueStoryAfterUi(WaitForStoryCameraDrag(node), node));
                    return StoryTransition<Map10RuntimeStory>.Wait;
                case "RankBreakThroughGuideNode":
                case "RankBreakThroughGuideInMapNode":
                case "RepairFurnitureNode":
                case "MapWearSkillNode":
                case "MapSkillDragGuideNode":
                case "MapWearEquipNode":
                case "HomeNPCPlayActionNode":
                case "HomePlayerPlayActionNode":
                case "MaskHeapCartItemUnlockButtonNode":
                case "FurnitureBedSleepNode":
                case "GetFurnitureHangUpAwardNode":
                case "UpgradeEquipNode":
                case "MaskCanUpgradeSkillNode":
                case "UpgradeSkillNode":
                case "MaskFirstMergeFoodNode":
                case "WaitCookingSelectItemNode":
                    nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "WaitMapTargetRegionActiveNode":
                    StoryBooleanFields targetRegion = JsonUtility.FromJson<StoryBooleanFields>(node.sourceJson);
                    if (IsStoryRegionActivated(targetRegion?.RegionId ?? 0))
                    {
                        nodeId = StoryNext(node, "Exit");
                        return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                    }
                    StartStoryWait(ContinueStoryWhenRegionActivated(targetRegion?.RegionId ?? 0, StoryNext(node, "Exit")));
                    return StoryTransition<Map10RuntimeStory>.Wait;
                case "MapEntityMoveNode":
                    int entityNodeId = StoryNext(node, "OperateEntity");
                    if (!storyEntities.TryGetValue(entityNodeId, out GameObject movingEntity))
                        throw new InvalidDataException("Official Map10 story move has no spawned entity: " + entityNodeId);
                    if (nativeStoryNpcs != null && nativeStoryNpcs.Owns(movingEntity))
                    {
                        StartStoryWait(MoveNativeStoryEntity(movingEntity, node));
                        return StoryTransition<Map10RuntimeStory>.Wait;
                    }
                    StartStoryWait(MoveStoryEntity(movingEntity, node.destinationX, node.destinationY,
                        Mathf.Max(0.1f, node.moveSpeed), StoryNext(node, "Exit")));
                    return StoryTransition<Map10RuntimeStory>.Wait;
                case "MapMeCharacterTransferNode":
                    StoryTransferFields transfer = JsonUtility.FromJson<StoryTransferFields>(node.sourceJson);
                    Map10RuntimeEntity transferTarget = null;
                    if (transfer.MapClassId == mapClassId)
                    {
                        int logicId = string.IsNullOrEmpty(transfer.LoEntityTag) ? transfer.LoEntityId
                            : mapLogicTags.Values.FirstOrDefault(value => value.MapClass == mapClassId
                                && value.Tag == transfer.LoEntityTag)?.LogicId ?? 0;
                        if (logicId != 0) mapEntities.TryGetValue(logicId, out transferTarget);
                    }
                    navigation.StartStoryTransfer(transferTarget, transfer.Direction,
                        () => resume(StoryNext(node, "Exit")));
                    return StoryTransition<Map10RuntimeStory>.Wait;
                case "EnterStoryWorldCameraNode":
                    if (nativeWorldCamera != null) { SetNativeStoryCamera(true, true); nativeStoryClickBlock.Apply(true); }
                    if (node.needHideUi) SetStoryWorldUiHidden(true);
                    nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "ExitStoryWorldCameraNode":
                    if (nativeWorldCamera != null) { SetNativeStoryCamera(false, true); nativeStoryClickBlock.Apply(false); }
                    storyCameraActive = false;
                    if (node.needShowUi) SetStoryWorldUiHidden(false);
                    nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "HideAllUINode":
                    SetStoryWorldUiHidden(true);
                    nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "ShowAllUINode":
                    SetStoryWorldUiHidden(false);
                    nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "WorldCameraNode":
                    if (nativeWorldCamera != null)
                    {
                        MoveNativeStoryCamera(activeStory, node).Forget();
                        return StoryTransition<Map10RuntimeStory>.Wait;
                    }
                    goto case "CameraMoveAndUnlockAreaNode";
                case "CameraMoveAndUnlockAreaNode":
                    if (nativeWorldCamera != null)
                    {
                        MoveNativeStoryCamera(activeStory, node, true).Forget();
                        return StoryTransition<Map10RuntimeStory>.Wait;
                    }
                    Vector2 cameraPoint = ResolveStoryCameraPoint(activeStory, node);
                    storyCameraTarget = StoryWorldPoint(cameraPoint.x, cameraPoint.y) + new Vector3(0f, 0f, -20f);
                    storyCameraSizeTarget = Mathf.Clamp(DefaultWorldCameraSize() + node.viewSizeOffset, 4f, 30f);
                    storyCameraActive = true;
                    StartStoryWait(ContinueStoryAfterDelay(node.duration, StoryNext(node, "Exit")));
                    return StoryTransition<Map10RuntimeStory>.Wait;
                case "SetMapLogicEntitySetStateNode":
                    ApplyStoryMapLogicStates(node.mapLogicStates);
                    if (node.endAsStoryFinish) SetStoryStatus(activeStory.key, 2);
                    nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                case "SubgraphRunNode":
                    if (!storySubgraphs.TryGetValue(node.subgraphName, out Map10RuntimeStory subgraph))
                        throw new InvalidDataException("Official Map" + mapClassId
                            + " story subgraph is not loaded: " + node.subgraphName);
                    return StoryTransition<Map10RuntimeStory>.Call(subgraph, StoryNext(node, "Exit"));
                case "PlayPlayableNode":
                    if (mapClassId == 13 || mapClassId == 16)
                    {
                        StartStoryWait(RunMainlineStoryPlayable(activeStory, node));
                        return StoryTransition<Map10RuntimeStory>.Wait;
                    }
                    if (string.IsNullOrWhiteSpace(node.playableAssetGuid)
                        || !officialPlayables.ContainsKey(node.playableAssetGuid))
                        throw new InvalidDataException("Official Map10 story playable is not loaded: " + node.playableAssetGuid);
                    if (node.playableAssetGuid == "9b248cde91299ee4287533b25b7dd468")
                    {
                        GameObject npc = storyEntities.OrderBy(value => value.Key).Select(value => value.Value)
                            .LastOrDefault(value => value != null);
                        if (npc != null) entityView.PlayStoryEntityAnimation(npc, "disappear_01");
                    }
                    if (node.waitPlayableStop)
                    {
                        StartStoryWait(ContinueStoryAfterDelay(node.playableDuration,
                            StoryNext(node, "Exit")));
                        return StoryTransition<Map10RuntimeStory>.Wait;
                    }
                    nodeId = StoryNext(node, "Exit");
                    return StoryTransition<Map10RuntimeStory>.Next(nodeId);
                default:
                    throw new InvalidDataException("Unsupported official Map10 story node: " + node.type);
            }
        }

    }
}
