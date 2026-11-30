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
public class NodeGraphWindowAttribute : Attribute
{
	public string WindowName { get; private set; }

	public NodeGraphWindowAttribute(string windowName)
	{
		WindowName = windowName;
	}
}
}
