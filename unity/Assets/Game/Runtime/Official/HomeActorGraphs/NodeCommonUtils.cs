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
public static class NodeCommonUtils
{
	private readonly struct OrderedDynamicPort
	{
		public OrderedDynamicPort(int index, NodePort port)
		{
			Index = index;
			Port = port;
		}

		public int Index { get; }

		public NodePort Port { get; }
	}

	public static T[] BuildOrderedChildArray<T>(Node node, string portFieldName) where T : Node
	{
		if ((Object)(object)node == (Object)null || string.IsNullOrWhiteSpace(portFieldName))
		{
			return Array.Empty<T>();
		}
		NodePort outputPort = node.GetOutputPort(portFieldName);
		OrderedDynamicPort[] array = CollectOrderedDynamicOutputPorts(node, portFieldName);
		int num = CountConnectedChildren<T>(outputPort);
		for (int i = 0; i < array.Length; i++)
		{
			num += CountConnectedChildren<T>(array[i].Port);
		}
		if (num == 0)
		{
			return Array.Empty<T>();
		}
		T[] array2 = new T[num];
		int writeIndex = 0;
		WriteConnectedChildren(outputPort, array2, ref writeIndex);
		for (int j = 0; j < array.Length; j++)
		{
			WriteConnectedChildren(array[j].Port, array2, ref writeIndex);
		}
		return array2;
	}

	public static HomeGraphNodeStatus SequenceTick<T>(HomeGraphExecutionContext context, T[] childNodes, int nodeId) where T : HomeGraphNodeBase
	{
		HomeNodeRuntimeState orCreateState = context.RuntimeStateStore.GetOrCreateState(nodeId);
		for (int i = orCreateState.ProgressIndex; i < childNodes.Length; i++)
		{
			switch (context.ExecuteNode(childNodes[i]))
			{
			case HomeGraphNodeStatus.Running:
				orCreateState.IsRunning = true;
				orCreateState.ProgressIndex = i;
				orCreateState.RunningStartTickIndex = context.CurrentTickIndex;
				context.RuntimeStateStore.SetState(nodeId, orCreateState);
				return HomeGraphNodeStatus.Running;
			case HomeGraphNodeStatus.Failure:
				ClearRunningState(context, nodeId);
				return HomeGraphNodeStatus.Failure;
			}
			orCreateState.ProgressIndex = i + 1;
			context.RuntimeStateStore.SetState(nodeId, orCreateState);
		}
		ClearRunningState(context, nodeId);
		return HomeGraphNodeStatus.Success;
	}

	private static int CountConnectedChildren<T>(NodePort outputPort) where T : Node
	{
		if (outputPort == null)
		{
			return 0;
		}
		int num = 0;
		for (int i = 0; i < outputPort.ConnectionCount; i++)
		{
			if (outputPort.GetConnection(i)?.node is T)
			{
				num++;
			}
		}
		return num;
	}

	private static void WriteConnectedChildren<T>(NodePort outputPort, T[] children, ref int writeIndex) where T : Node
	{
		if (outputPort == null)
		{
			return;
		}
		for (int i = 0; i < outputPort.ConnectionCount; i++)
		{
			if (outputPort.GetConnection(i)?.node is T val)
			{
				children[writeIndex] = val;
				writeIndex++;
			}
		}
	}

	private static OrderedDynamicPort[] CollectOrderedDynamicOutputPorts(Node node, string portFieldName)
	{
		string text = portFieldName + " ";
		int num = 0;
		foreach (NodePort dynamicOutput in node.DynamicOutputs)
		{
			if (dynamicOutput.fieldName.StartsWith(text))
			{
				num++;
			}
		}
		if (num == 0)
		{
			return Array.Empty<OrderedDynamicPort>();
		}
		OrderedDynamicPort[] array = new OrderedDynamicPort[num];
		int num2 = 0;
		foreach (NodePort dynamicOutput2 in node.DynamicOutputs)
		{
			if (dynamicOutput2.fieldName.StartsWith(text))
			{
				array[num2] = new OrderedDynamicPort(TryParseDynamicPortIndex(dynamicOutput2.fieldName, text), dynamicOutput2);
				num2++;
			}
		}
		Array.Sort(array, CompareOrderedDynamicPort);
		return array;
	}

	private static int CompareOrderedDynamicPort(OrderedDynamicPort left, OrderedDynamicPort right)
	{
		return left.Index.CompareTo(right.Index);
	}

	private static int TryParseDynamicPortIndex(string fieldName, string dynamicPortPrefix)
	{
		if (string.IsNullOrWhiteSpace(fieldName) || !fieldName.StartsWith(dynamicPortPrefix))
		{
			return int.MaxValue;
		}
		if (!int.TryParse(fieldName.Substring(dynamicPortPrefix.Length), out var result))
		{
			return int.MaxValue;
		}
		return result;
	}

	private static void ClearRunningState(HomeGraphExecutionContext context, int nodeId)
	{
		HomeNodeRuntimeState orCreateState = context.RuntimeStateStore.GetOrCreateState(nodeId);
		orCreateState.IsRunning = false;
		orCreateState.ProgressIndex = 0;
		orCreateState.RunningStartTickIndex = -1;
		context.RuntimeStateStore.SetState(nodeId, orCreateState);
	}
}
}
