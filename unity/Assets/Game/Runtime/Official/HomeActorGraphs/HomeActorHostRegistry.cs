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
public sealed class HomeActorHostRegistry : IHomeActorHostRegistry
{
	private readonly Dictionary<HomeActorHostKey, IHomeActorHost> mHostDict = new Dictionary<HomeActorHostKey, IHomeActorHost>();

	public void RegisterHost(IHomeActorHost host)
	{
		if (host == null || host.ActorId <= 0)
		{
			return;
		}
		HomeActorHostKey homeActorHostKey = new HomeActorHostKey(host.ActorType, host.ActorId);
		bool enabled = default;
		if (mHostDict.ContainsKey(homeActorHostKey))
		{

			Debug.LogWarning("Official HomeActorHostRegistry.RegisterHost");
		}
		mHostDict[homeActorHostKey] = host;
	}

	public void UnregisterHost(IHomeActorHost host)
	{
		if (host != null && host.ActorId > 0)
		{
			HomeActorHostKey key = new HomeActorHostKey(host.ActorType, host.ActorId);
			mHostDict.Remove(key);
		}
	}

	public bool TryGetExecutionHost(HomeCharacterType actorType, long actorId, out IHomeActorExecutionHost host)
	{
		host = null;
		if (actorId <= 0)
		{
			return false;
		}
		HomeActorHostKey key = new HomeActorHostKey(actorType, actorId);
		if (mHostDict.TryGetValue(key, out var value) && value is IHomeActorExecutionHost homeActorExecutionHost)
		{
			host = homeActorExecutionHost;
			return true;
		}
		return false;
	}
}
}
