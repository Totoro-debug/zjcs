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
public class DefaultXNodeReflectionProvider : IXNodeReflectionProvider
{
	public List<Type> GetAllTypes()
	{
		Type baseType = typeof(Node);
		List<Type> list = new List<Type>();
		Assembly[] assemblies = AppDomain.CurrentDomain.GetAssemblies();
		foreach (Assembly assembly in assemblies)
		{
			string text = assembly.GetName().Name;
			int num = text.IndexOf('.');
			if (num != -1)
			{
				text = text.Substring(0, num);
			}
			switch (text)
			{
			case "UnityEditor":
			case "UnityEngine":
			case "Unity":
			case "System":
			case "mscorlib":
			case "Microsoft":
				continue;
			}
			list.AddRange((from t in assembly.GetTypes()
				where !t.IsAbstract && baseType.IsAssignableFrom(t)
				select t).ToArray());
		}
		return list;
	}
}
}
