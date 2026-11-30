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
public abstract class Node : ScriptableObject
{
	public enum ShowBackingValue
	{
		Never,
		Unconnected,
		Always
	}

	public enum ConnectionType
	{
		Multiple,
		Override
	}

	public enum TypeConstraint
	{
		None,
		Inherited,
		Strict,
		InheritedInverse,
		InheritedAny
	}

	public enum FlowConnectionType
	{
		None,
		Branch,
		Main
	}

	[AttributeUsage(AttributeTargets.Field)]
	public class InputAttribute : Attribute
	{
		public ShowBackingValue backingValue;

		public ConnectionType connectionType;

		public bool dynamicPortList;

		public TypeConstraint typeConstraint;

		public FlowConnectionType flowConnectionType;

		[Obsolete("Use dynamicPortList instead")]
		public bool instancePortList
		{
			get
			{
				return dynamicPortList;
			}
			set
			{
				dynamicPortList = value;
			}
		}

		public InputAttribute(ShowBackingValue backingValue = ShowBackingValue.Unconnected, ConnectionType connectionType = ConnectionType.Multiple, TypeConstraint typeConstraint = TypeConstraint.None, bool dynamicPortList = false, FlowConnectionType flowConnectionType = FlowConnectionType.Branch)
		{
			this.backingValue = backingValue;
			this.connectionType = connectionType;
			this.dynamicPortList = dynamicPortList;
			this.typeConstraint = typeConstraint;
			this.flowConnectionType = flowConnectionType;
		}
	}

	[AttributeUsage(AttributeTargets.Field)]
	public class OutputAttribute : Attribute
	{
		public ShowBackingValue backingValue;

		public ConnectionType connectionType;

		public bool dynamicPortList;

		public TypeConstraint typeConstraint;

		public FlowConnectionType flowConnectionType;

		[Obsolete("Use dynamicPortList instead")]
		public bool instancePortList
		{
			get
			{
				return dynamicPortList;
			}
			set
			{
				dynamicPortList = value;
			}
		}

		public OutputAttribute(ShowBackingValue backingValue = ShowBackingValue.Never, ConnectionType connectionType = ConnectionType.Multiple, TypeConstraint typeConstraint = TypeConstraint.None, bool dynamicPortList = false, FlowConnectionType flowConnectionType = FlowConnectionType.Branch)
		{
			this.backingValue = backingValue;
			this.connectionType = connectionType;
			this.dynamicPortList = dynamicPortList;
			this.typeConstraint = typeConstraint;
			this.flowConnectionType = flowConnectionType;
		}

		[Obsolete("Use constructor with TypeConstraint")]
		public OutputAttribute(ShowBackingValue backingValue, ConnectionType connectionType, bool dynamicPortList)
			: this(backingValue, connectionType, TypeConstraint.None, dynamicPortList)
		{
		}
	}

	[AttributeUsage(AttributeTargets.Class, AllowMultiple = false)]
	public class CreateNodeMenuAttribute : Attribute
	{
		public string menuName;

		public int order;

		public CreateNodeMenuAttribute(string menuName)
		{
			this.menuName = menuName;
			order = 0;
		}

		public CreateNodeMenuAttribute(string menuName, int order)
		{
			this.menuName = menuName;
			this.order = order;
		}
	}

	[AttributeUsage(AttributeTargets.Class, AllowMultiple = false)]
	public class DisallowMultipleNodesAttribute : Attribute
	{
		public int max;

		public DisallowMultipleNodesAttribute(int max = 1)
		{
			this.max = max;
		}
	}

	[AttributeUsage(AttributeTargets.Class, AllowMultiple = false)]
	public class NodeTintAttribute : Attribute
	{
		public Color color;

		public NodeTintAttribute(float r, float g, float b)
		{
			color = new Color(r, g, b);
		}

		public NodeTintAttribute(string hex)
		{
			ColorUtility.TryParseHtmlString(hex, out color);
		}

		public NodeTintAttribute(byte r, byte g, byte b)
		{
			color = (Color)new Color32(r, g, b, byte.MaxValue);
		}
	}

	[AttributeUsage(AttributeTargets.Class, AllowMultiple = false)]
	public class NodeWidthAttribute : Attribute
	{
		public int width;

		public NodeWidthAttribute(int width)
		{
			this.width = width;
		}
	}

	[Serializable]
	public class NodePortDictionary : Dictionary<string, NodePort>, ISerializationCallbackReceiver
	{
		[SerializeField]
		private List<string> keys = new List<string>();

		[SerializeField]
		private List<NodePort> values = new List<NodePort>();

		public void OnBeforeSerialize()
		{
			keys.Clear();
			values.Clear();
			keys.Capacity = Count;
			values.Capacity = Count;
			using Enumerator enumerator = GetEnumerator();
			while (enumerator.MoveNext())
			{
				KeyValuePair<string, NodePort> current = enumerator.Current;
				keys.Add(current.Key);
				values.Add(current.Value);
			}
		}

		public void OnAfterDeserialize()
		{
			Clear();
			base.EnsureCapacity(keys.Count);
			if (keys.Count != values.Count)
			{
				throw new Exception("there are " + keys.Count + " keys and " + values.Count + " values after deserialization. Make sure that both key and value types are serializable.");
			}
			for (int i = 0; i < keys.Count; i++)
			{
				Add(keys[i], values[i]);
			}
		}
	}

	[JsonIgnore]
	[SerializeField]
	public NodeGraph graph;

	[JsonIgnore]
	[SerializeField]
	public Vector2 position;

	[JsonRequired]
	[SerializeField]
	protected NodePortDictionary ports = new NodePortDictionary();

	[HideInInspector]
	[SerializeField]
	public int NodeId = -1;

	[HideInInspector]
	[SerializeField]
	public string Mono = "";

	[HideInInspector]
	[SerializeField]
	public bool IsMonoShow;

	[JsonIgnore]
	public static NodeGraph graphHotfix;

	[JsonIgnore]
	public IEnumerable<NodePort> Ports
	{
		get
		{
			foreach (NodePort value in ports.Values)
			{
				yield return value;
			}
		}
	}

	[JsonIgnore]
	public IEnumerable<NodePort> Outputs
	{
		get
		{
			foreach (NodePort port in Ports)
			{
				if (port.IsOutput)
				{
					yield return port;
				}
			}
		}
	}

	[JsonIgnore]
	public IEnumerable<NodePort> Inputs
	{
		get
		{
			foreach (NodePort port in Ports)
			{
				if (port.IsInput)
				{
					yield return port;
				}
			}
		}
	}

	[JsonIgnore]
	public IEnumerable<NodePort> DynamicPorts
	{
		get
		{
			foreach (NodePort port in Ports)
			{
				if (port.IsDynamic)
				{
					yield return port;
				}
			}
		}
	}

	[JsonIgnore]
	public IEnumerable<NodePort> DynamicOutputs
	{
		get
		{
			foreach (NodePort port in Ports)
			{
				if (port.IsDynamic && port.IsOutput)
				{
					yield return port;
				}
			}
		}
	}

	[JsonIgnore]
	public IEnumerable<NodePort> DynamicInputs
	{
		get
		{
			foreach (NodePort port in Ports)
			{
				if (port.IsDynamic && port.IsInput)
				{
					yield return port;
				}
			}
		}
	}

	public bool ShouldBeHiden { get; set; }

	public void SetNodeId(int id)
	{
		NodeId = id;
	}

	public int GetNodeId()
	{
		return NodeId;
	}

	public virtual bool PortInputIsAllowAnyConnect()
	{
		return false;
	}

	public virtual bool PortOutIsAllowAnyConnect()
	{
		return false;
	}

	public virtual bool CanGetValue()
	{
		return false;
	}

	protected void OnEnable()
	{
		if ((Object)(object)graphHotfix != (Object)null)
		{
			graph = graphHotfix;
		}
		graphHotfix = null;
		UpdatePorts();
		Init();
	}

	public void UpdatePorts()
	{
		NodeDataCache.UpdatePorts(this, ports);
	}

	public virtual void RefreshNode()
	{
	}

	protected virtual void Init()
	{
	}

	public void VerifyConnections()
	{
		foreach (NodePort port in Ports)
		{
			port.VerifyConnections();
		}
	}

	public NodePort AddDynamicInput(Type type, ConnectionType connectionType = ConnectionType.Multiple, TypeConstraint typeConstraint = TypeConstraint.None, FlowConnectionType flowConnectionType = FlowConnectionType.Branch, string fieldName = null)
	{
		return AddDynamicPort(type, NodePort.IO.Input, connectionType, typeConstraint, flowConnectionType, fieldName);
	}

	public NodePort AddDynamicOutput(Type type, ConnectionType connectionType = ConnectionType.Multiple, TypeConstraint typeConstraint = TypeConstraint.None, FlowConnectionType flowConnectionType = FlowConnectionType.Branch, string fieldName = null)
	{
		return AddDynamicPort(type, NodePort.IO.Output, connectionType, typeConstraint, flowConnectionType, fieldName);
	}

	private NodePort AddDynamicPort(Type type, NodePort.IO direction, ConnectionType connectionType = ConnectionType.Multiple, TypeConstraint typeConstraint = TypeConstraint.None, FlowConnectionType flowConnectionType = FlowConnectionType.Branch, string fieldName = null)
	{
		if (fieldName == null)
		{
			fieldName = "dynamicInput_0";
			int num = 0;
			while (HasPort(fieldName))
			{
				fieldName = "dynamicInput_" + ++num;
			}
		}
		else if (HasPort(fieldName))
		{
			Debug.LogWarning((object)("Port '" + fieldName + "' already exists in " + ((Object)this).name), (Object)(object)this);
			return ports[fieldName];
		}
		NodePort nodePort = new NodePort(fieldName, type, direction, connectionType, typeConstraint, flowConnectionType, this);
		ports.Add(fieldName, nodePort);
		return nodePort;
	}

	public void RemoveDynamicPort(string fieldName)
	{
		if (GetPort(fieldName) == null)
		{
			throw new ArgumentException("port " + fieldName + " doesn't exist");
		}
		RemoveDynamicPort(GetPort(fieldName));
	}

	public void RemoveDynamicPort(NodePort port)
	{
		if (port == null)
		{
			throw new ArgumentNullException("port");
		}
		if (port.IsStatic)
		{
			throw new ArgumentException("cannot remove static port");
		}
		port.ClearConnections();
		ports.Remove(port.fieldName);
	}

	[ContextMenu("Clear Dynamic Ports")]
	public void ClearDynamicPorts()
	{
		foreach (NodePort item in new List<NodePort>(DynamicPorts))
		{
			RemoveDynamicPort(item);
		}
	}

	public NodePort GetOutputPort(string fieldName)
	{
		NodePort port = GetPort(fieldName);
		if (port == null || port.direction != NodePort.IO.Output)
		{
			return null;
		}
		return port;
	}

	public NodePort GetInputPort(string fieldName)
	{
		NodePort port = GetPort(fieldName);
		if (port == null || port.direction != NodePort.IO.Input)
		{
			return null;
		}
		return port;
	}

	public NodePort GetPort(string fieldName)
	{
		if (ports.TryGetValue(fieldName, out var value))
		{
			return value;
		}
		return null;
	}

	public bool HasPort(string fieldName)
	{
		return ports.ContainsKey(fieldName);
	}



	public T GetInputValue<T>(string fieldName, T fallback = default(T))
	{
		NodePort port = GetPort(fieldName);
		if (port != null && port.IsConnected)
		{
			return port.GetInputValue<T>();
		}
		return fallback;
	}

	public T[] GetInputValues<T>(string fieldName, params T[] fallback)
	{
		NodePort port = GetPort(fieldName);
		if (port != null && port.IsConnected)
		{
			return port.GetInputValues<T>();
		}
		return fallback;
	}

	public object GetInputValue(string fieldName)
	{
		NodePort port = GetPort(fieldName);
		if (port != null && port.IsConnected)
		{
			return port.GetInputValue();
		}
		return null;
	}

	public T[] GetInputValues<T>(string fieldName)
	{
		NodePort port = GetPort(fieldName);
		if (port != null && port.IsConnected)
		{
			return port.GetInputValues<T>();
		}
		return null;
	}

	public virtual object GetValue(NodePort port)
	{
		Debug.LogWarning((object)("No GetValue(NodePort port) override defined for " + ((object)this).GetType()));
		return null;
	}

	public virtual void OnCreateConnection(NodePort from, NodePort to)
	{
	}

	public virtual void OnRemoveConnection(NodePort port)
	{
	}

	public void ClearConnections()
	{
		foreach (NodePort port in Ports)
		{
			port.ClearConnections();
		}
	}

	public virtual object GetExportedNode()
	{
		return null;
	}

	public virtual (string, string) GetBlockboardData()
	{
		return ("", "");
	}

	public virtual Dictionary<int, Dictionary<string, object>> GetConnectedInputsByPort<NodeType>(NodePort port)
	{
		if (port == null || !port.IsConnected)
		{
			return null;
		}
		Dictionary<int, Dictionary<string, object>> result = new Dictionary<int, Dictionary<string, object>>();
		port.GetConnectedInputs<NodeType>(ref result);
		return result;
	}

	public virtual Dictionary<int, Dictionary<string, object>> GetConnectedInputs<NodeType>()
	{
		Dictionary<int, Dictionary<string, object>> result = null;
		foreach (NodePort input in Inputs)
		{
			if (input != null && input.IsConnected)
			{
				if (result == null)
				{
					result = new Dictionary<int, Dictionary<string, object>>();
				}
				input.GetConnectedInputs<NodeType>(ref result);
			}
		}
		return result;
	}

	public void AddDynamicPort(string fieldName, NodePort port)
	{
		if (HasPort(fieldName))
		{
			Debug.LogWarning((object)("Port " + fieldName + " already exist in " + ((Object)this).name));
		}
		else
		{
			ports.Add(fieldName, port);
		}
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
