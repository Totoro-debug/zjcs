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
public class SceneGraph : MonoBehaviour
{
	public NodeGraph graph;
}
public class SceneGraph<T> : SceneGraph where T : NodeGraph
{
	public new T graph
	{
		get
		{
			return base.graph as T;
		}
		set
		{
			base.graph = value;
		}
	}
}
}
