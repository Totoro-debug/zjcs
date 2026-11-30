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
internal readonly struct HomeActorHostKey : IEquatable<HomeActorHostKey>
{
	public HomeActorHostKey(HomeCharacterType actorType, long actorId)
	{
		ActorType = actorType;
		ActorId = actorId;
	}

	public HomeCharacterType ActorType { get; }

	public long ActorId { get; }

	public bool Equals(HomeActorHostKey other)
	{
		if (ActorType == other.ActorType)
		{
			return ActorId == other.ActorId;
		}
		return false;
	}

	public override bool Equals(object obj)
	{
		if (obj is HomeActorHostKey other)
		{
			return Equals(other);
		}
		return false;
	}

	public override int GetHashCode()
	{
		return ((int)ActorType * 397) ^ ActorId.GetHashCode();
	}
}
}
