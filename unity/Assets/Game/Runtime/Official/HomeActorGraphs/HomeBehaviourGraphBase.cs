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
public abstract class HomeBehaviourGraphBase<TRootNode> : NodeGraph where TRootNode : HomeGraphNodeBase
{
	private TRootNode mCachedRootNode;

	public TRootNode RootNode => mCachedRootNode ?? (mCachedRootNode = FindRootNode());

	protected override void OnAddNode(Node node)
	{
		base.OnAddNode(node);
		RegisterGraphNode(node);
	}

	protected override void OnCopyNode(Node node)
	{
		base.OnCopyNode(node);
		RegisterGraphNode(node);
	}

	private TRootNode FindRootNode()
	{
		foreach (Node node in nodes)
		{
			if (node is TRootNode result)
			{
				return result;
			}
		}
		return null;
	}

	private void RegisterGraphNode(Node node)
	{
		if (node is HomeGraphNodeBase homeGraphNodeBase)
		{
			AssignNodeId(node);
			mCachedRootNode = null;
			homeGraphNodeBase.OnAddedToGraph(this);
		}
	}

	private void AssignNodeId(Node node)
	{
		int num = -1;
		foreach (Node node2 in nodes)
		{
			if ((Object)(object)node2 != (Object)null && node2.NodeId > num)
			{
				num = node2.NodeId;
			}
		}
		node.SetNodeId(num + 1);
	}
}
}
