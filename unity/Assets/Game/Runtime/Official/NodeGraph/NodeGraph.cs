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
[Serializable]
public abstract class NodeGraph : ScriptableObject
{
	[AttributeUsage(AttributeTargets.Class, AllowMultiple = true)]
	public class RequireNodeAttribute : Attribute
	{
		public Type type0;

		public Type type1;

		public Type type2;

		public RequireNodeAttribute(Type type)
		{
			type0 = type;
			type1 = null;
			type2 = null;
		}

		public RequireNodeAttribute(Type type, Type type2)
		{
			type0 = type;
			type1 = type2;
			this.type2 = null;
		}

		public RequireNodeAttribute(Type type, Type type2, Type type3)
		{
			type0 = type;
			type1 = type2;
			this.type2 = type3;
		}

		public bool Requires(Type type)
		{
			if (type == null)
			{
				return false;
			}
			if (type == type0)
			{
				return true;
			}
			if (type == type1)
			{
				return true;
			}
			if (type == type2)
			{
				return true;
			}
			return false;
		}
	}

	[SerializeField]
	public List<Node> nodes = new List<Node>();

	public T AddNode<T>() where T : Node
	{
		return AddNode(typeof(T)) as T;
	}

	public virtual Node AddNode(Type type)
	{
		Node.graphHotfix = this;
		Node node = ScriptableObject.CreateInstance(type) as Node;
		node.graph = this;
		OnAddNode(node);
		nodes.Add(node);
		return node;
	}

	protected virtual void OnAddNode(Node node)
	{
	}

	public virtual Node CopyNode(Node original)
	{
		Node.graphHotfix = this;
		Node node = Object.Instantiate<Node>(original);
		node.graph = this;
		node.ClearConnections();
		OnCopyNode(node);
		nodes.Add(node);
		return node;
	}

	protected virtual void OnCopyNode(Node node)
	{
	}

	public virtual void RemoveNode(Node node)
	{
		node.ClearConnections();
		nodes.Remove(node);
		if (Application.isPlaying)
		{
			Object.Destroy((Object)(object)node);
		}
	}

	public virtual void Clear()
	{
		if (Application.isPlaying)
		{
			for (int i = 0; i < nodes.Count; i++)
			{
				if ((Object)(object)nodes[i] != (Object)null)
				{
					Object.Destroy((Object)(object)nodes[i]);
				}
			}
		}
		nodes.Clear();
	}

	public virtual NodeGraph Copy()
	{
		NodeGraph nodeGraph = Object.Instantiate<NodeGraph>(this);
		for (int i = 0; i < nodes.Count; i++)
		{
			if (!((Object)(object)nodes[i] == (Object)null))
			{
				Node.graphHotfix = nodeGraph;
				Node node = Object.Instantiate<Node>(nodes[i]);
				node.graph = nodeGraph;
				OnCopy(node);
				nodeGraph.nodes[i] = node;
			}
		}
		for (int j = 0; j < nodeGraph.nodes.Count; j++)
		{
			if ((Object)(object)nodeGraph.nodes[j] == (Object)null)
			{
				continue;
			}
			foreach (NodePort port in nodeGraph.nodes[j].Ports)
			{
				port.Redirect(nodes, nodeGraph.nodes);
			}
		}
		return nodeGraph;
	}

	protected virtual void OnCopy(Node node)
	{
	}

	protected virtual void OnDestroy()
	{
		Clear();
	}

	public Node GetGraphNode(int nodeId)
	{
		foreach (Node node in nodes)
		{
			if (!((Object)null == (Object)(object)node) && node.NodeId == nodeId)
			{
				return node;
			}
		}
		return null;
	}

	public string GetName()
	{
		if (!((Object)(object)this == (Object)null))
		{
			return ((Object)this).name;
		}
		return "invalid name";
	}
}
}
