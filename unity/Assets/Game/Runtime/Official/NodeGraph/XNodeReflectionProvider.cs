// Current official Home graph runtime; see the source manifest.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using UnityEngine;
using UnityEngine.Serialization;
using Newtonsoft.Json;
using Object = UnityEngine.Object;
using Random = UnityEngine.Random;
namespace Zjcs.Official.NodeGraph
{
public class XNodeReflectionProvider : IXNodeReflectionProvider
{
    public List<Type> GetAllTypes() => new List<Type>
    {
        Type.GetType("Zjcs.Official.HomeActorGraphs.ActionApplyRenderPresetNode, Zjcs.Official.HomeActorGraphs", true),
        Type.GetType("Zjcs.Official.HomeActorGraphs.ActionEventNode, Zjcs.Official.HomeActorGraphs", true),
        Type.GetType("Zjcs.Official.HomeActorGraphs.ActionFadeNode, Zjcs.Official.HomeActorGraphs", true),
        Type.GetType("Zjcs.Official.HomeActorGraphs.ActionFinishNode, Zjcs.Official.HomeActorGraphs", true),
        Type.GetType("Zjcs.Official.HomeActorGraphs.ActionImmediateEntryConditionNode, Zjcs.Official.HomeActorGraphs", true),
        Type.GetType("Zjcs.Official.HomeActorGraphs.ActionLoopNode, Zjcs.Official.HomeActorGraphs", true),
        Type.GetType("Zjcs.Official.HomeActorGraphs.ActionMoveToAnchorByDurationNode, Zjcs.Official.HomeActorGraphs", true),
        Type.GetType("Zjcs.Official.HomeActorGraphs.ActionMoveToAnchorNode, Zjcs.Official.HomeActorGraphs", true),
        Type.GetType("Zjcs.Official.HomeActorGraphs.ActionMoveToRandomConnectedRouteEdgeNode, Zjcs.Official.HomeActorGraphs", true),
        Type.GetType("Zjcs.Official.HomeActorGraphs.ActionMoveToSelectedTargetNode, Zjcs.Official.HomeActorGraphs", true),
        Type.GetType("Zjcs.Official.HomeActorGraphs.ActionPlayableNode, Zjcs.Official.HomeActorGraphs", true),
        Type.GetType("Zjcs.Official.HomeActorGraphs.ActionPlayAnimationNode, Zjcs.Official.HomeActorGraphs", true),
        Type.GetType("Zjcs.Official.HomeActorGraphs.ActionPlayOverrideClipNode, Zjcs.Official.HomeActorGraphs", true),
        Type.GetType("Zjcs.Official.HomeActorGraphs.ActionProfessionConditionNode, Zjcs.Official.HomeActorGraphs", true),
        Type.GetType("Zjcs.Official.HomeActorGraphs.ActionRandomNode, Zjcs.Official.HomeActorGraphs", true),
        Type.GetType("Zjcs.Official.HomeActorGraphs.ActionRootNode, Zjcs.Official.HomeActorGraphs", true),
        Type.GetType("Zjcs.Official.HomeActorGraphs.ActionSequenceNode, Zjcs.Official.HomeActorGraphs", true),
        Type.GetType("Zjcs.Official.HomeActorGraphs.ActionSetDirectionNode, Zjcs.Official.HomeActorGraphs", true),
        Type.GetType("Zjcs.Official.HomeActorGraphs.ActionSetSleepClothNode, Zjcs.Official.HomeActorGraphs", true),
        Type.GetType("Zjcs.Official.HomeActorGraphs.ActionSexConditionNode, Zjcs.Official.HomeActorGraphs", true),
        Type.GetType("Zjcs.Official.HomeActorGraphs.ActionSnapToAnchorNode, Zjcs.Official.HomeActorGraphs", true),
        Type.GetType("Zjcs.Official.HomeActorGraphs.ActionSnapToWorldPositionNode, Zjcs.Official.HomeActorGraphs", true),
        Type.GetType("Zjcs.Official.HomeActorGraphs.ActionWaitAndKeepNode, Zjcs.Official.HomeActorGraphs", true),
        Type.GetType("Zjcs.Official.HomeActorGraphs.ActionWaitNode, Zjcs.Official.HomeActorGraphs", true),
        Type.GetType("Zjcs.Official.HomeActorGraphs.ActionWaitPlannedDurationNode, Zjcs.Official.HomeActorGraphs", true),
        Type.GetType("Zjcs.Official.HomeActorGraphs.DecisionConsumeForcedBehaviourNode, Zjcs.Official.HomeActorGraphs", true),
        Type.GetType("Zjcs.Official.HomeActorGraphs.DecisionFailureNode, Zjcs.Official.HomeActorGraphs", true),
        Type.GetType("Zjcs.Official.HomeActorGraphs.DecisionRootNode, Zjcs.Official.HomeActorGraphs", true),
        Type.GetType("Zjcs.Official.HomeActorGraphs.DecisionSelectorNode, Zjcs.Official.HomeActorGraphs", true),
        Type.GetType("Zjcs.Official.HomeActorGraphs.DecisionSelectSleepClothBehaviourNode, Zjcs.Official.HomeActorGraphs", true),
        Type.GetType("Zjcs.Official.HomeActorGraphs.DecisionSelectTargetNode, Zjcs.Official.HomeActorGraphs", true),
        Type.GetType("Zjcs.Official.HomeActorGraphs.DecisionSelectTimedBehaviourNode, Zjcs.Official.HomeActorGraphs", true),
        Type.GetType("Zjcs.Official.HomeActorGraphs.DecisionSequenceNode, Zjcs.Official.HomeActorGraphs", true),
        Type.GetType("Zjcs.Official.HomeActorGraphs.DecisionSuccessNode, Zjcs.Official.HomeActorGraphs", true),
    };
}
}
