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
using System.Diagnostics;
using Debug = UnityEngine.Debug;
using Zjcs.Official.NodeGraph;
using Zjcs.Official.HomeEntityBindings;
using Zjcs.Official.HomeNavigation;
using Zjcs.Official.HomeActorSchedule;
using Zjcs.Official.HomeEnvironmentTime;
using Sex = Zjcs.Official.ProfessionUI.Sex;
using ActionEventData = Zjcs.Official.HomeFurniture.ActionEventData;
using BehaviourActTiming = Zjcs.Official.HomeModelEnvironment.BehaviourActTiming;
namespace Zjcs.Official.HomeActorGraphs
{
using NodeGraph = Zjcs.Official.NodeGraph.NodeGraph;
public abstract class HomeDecisionCompositeNodeBase : HomeDecisionNodeBase
{
	private readonly HomeTypedCompositeNodeSupport<HomeDecisionNodeBase> mCompositeNodeSupport = new HomeTypedCompositeNodeSupport<HomeDecisionNodeBase>();

	protected abstract string ChildrenPortFieldName { get; }

	public HomeDecisionNodeBase[] GetOrderedChildren()
	{
		return mCompositeNodeSupport.GetOrderedChildren(this, ChildrenPortFieldName);
	}

	public override void OnAddedToGraph(NodeGraph graph)
	{
		base.OnAddedToGraph(graph);
		mCompositeNodeSupport.OnAddedToGraph();
	}

	public override void OnCreateConnection(NodePort from, NodePort to)
	{
		mCompositeNodeSupport.OnCreateConnection(this, ChildrenPortFieldName, from, to);
	}

	public override void OnRemoveConnection(NodePort port)
	{
		mCompositeNodeSupport.OnRemoveConnection(this, ChildrenPortFieldName, port);
	}

	public override void RefreshNode()
	{
		base.RefreshNode();
		mCompositeNodeSupport.RefreshNode();
	}
}
}
