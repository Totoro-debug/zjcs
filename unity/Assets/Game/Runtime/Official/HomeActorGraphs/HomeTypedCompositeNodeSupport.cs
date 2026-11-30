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
internal sealed class HomeTypedCompositeNodeSupport<TChildNode> where TChildNode : HomeGraphNodeBase
{
	private readonly HomeOrderedChildrenCache<TChildNode> mOrderedChildrenCache = new HomeOrderedChildrenCache<TChildNode>();

	public TChildNode[] GetOrderedChildren(Node owner, string childrenPortFieldName)
	{
		return mOrderedChildrenCache.GetOrderedChildren(owner, childrenPortFieldName);
	}

	public void OnAddedToGraph()
	{
		mOrderedChildrenCache.MarkDirty();
	}

	public void OnCreateConnection(Node owner, string childrenPortFieldName, NodePort from, NodePort to)
	{
		mOrderedChildrenCache.MarkDirtyIfChildrenPort(owner, childrenPortFieldName, from);
		mOrderedChildrenCache.MarkDirtyIfChildrenPort(owner, childrenPortFieldName, to);
	}

	public void OnRemoveConnection(Node owner, string childrenPortFieldName, NodePort port)
	{
		mOrderedChildrenCache.MarkDirtyIfChildrenPort(owner, childrenPortFieldName, port);
	}

	public void RefreshNode()
	{
		mOrderedChildrenCache.MarkDirty();
	}
}
}
