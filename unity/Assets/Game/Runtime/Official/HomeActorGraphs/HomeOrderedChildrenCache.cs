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
internal sealed class HomeOrderedChildrenCache<TChildNode> where TChildNode : HomeGraphNodeBase
{
	private TChildNode[] mOrderedChildren = Array.Empty<TChildNode>();

	private bool mIsDirty = true;

	public TChildNode[] GetOrderedChildren(Node owner, string childrenPortFieldName)
	{
		if (mIsDirty)
		{
			Rebuild(owner, childrenPortFieldName);
		}
		return mOrderedChildren;
	}

	public void MarkDirty()
	{
		mIsDirty = true;
	}

	public void MarkDirtyIfChildrenPort(Node owner, string childrenPortFieldName, NodePort port)
	{
		if (IsChildrenPort(owner, childrenPortFieldName, port))
		{
			mIsDirty = true;
		}
	}

	private void Rebuild(Node owner, string childrenPortFieldName)
	{
		mOrderedChildren = NodeCommonUtils.BuildOrderedChildArray<TChildNode>(owner, childrenPortFieldName);
		mIsDirty = false;
	}

	private static bool IsChildrenPort(Node owner, string childrenPortFieldName, NodePort port)
	{
		if ((Object)(object)owner == (Object)null || port == null || (Object)(object)port.node != (Object)(object)owner || !port.IsOutput)
		{
			return false;
		}
		if (!(port.fieldName == childrenPortFieldName))
		{
			return port.fieldName.StartsWith(childrenPortFieldName + " ");
		}
		return true;
	}
}
}
