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
public sealed class HomeNavigatorService : IHomeNavigatorService
{
	private readonly Dictionary<(HomeCharacterType, long), HomeNavigatorRunner> mRunners = new Dictionary<(HomeCharacterType, long), HomeNavigatorRunner>();

	private readonly IHomeActorHostRegistry mHostRegistry;

	private readonly IHomeRuntimeBindingCacheService mCacheService;

	public HomeNavigatorService(IHomeActorHostRegistry hostRegistry, IHomeRuntimeBindingCacheService cacheService)
	{
		mHostRegistry = hostRegistry;
		mCacheService = cacheService;
	}

	public bool StartUnitPointNavigation(HomeNavigatorStartArgs args, out HomeFailureReason failureReason)
	{
		failureReason = HomeFailureReason.None;
		if (IsRunning(args.ActorId, args.ActorType))
		{
			failureReason = HomeFailureReason.ActorBusy;
			return false;
		}
		HomeNavigatorRunner homeNavigatorRunner = CreateRunner(args.ActorId, args.ActorType, args.MoveSpeed);
		if (homeNavigatorRunner == null)
		{
			failureReason = HomeFailureReason.RequestError;
			return false;
		}
		if (!homeNavigatorRunner.StartUnitPoint(args, out failureReason))
		{
			return false;
		}
		if (homeNavigatorRunner.GetState() == EHomeNavigatorState.Success)
		{
			return true;
		}
		mRunners[(args.ActorType, args.ActorId)] = homeNavigatorRunner;
		return true;
	}

	public HomeNavigatorTickResult Tick(long actorId, HomeCharacterType actorType, float deltaTime)
	{
		(HomeCharacterType, long) key = (actorType, actorId);
		if (!mRunners.TryGetValue(key, out var value))
		{
			return new HomeNavigatorTickResult(EHomeNavigatorState.Idle, HomeFailureReason.None);
		}
		EHomeNavigatorState eHomeNavigatorState = value.Tick(deltaTime, out var failureReason);
		if (eHomeNavigatorState == EHomeNavigatorState.Success || eHomeNavigatorState == EHomeNavigatorState.Failure)
		{
			mRunners.Remove(key);
		}
		return new HomeNavigatorTickResult(eHomeNavigatorState, failureReason);
	}

	public void Abort(long actorId, HomeCharacterType actorType)
	{
		(HomeCharacterType, long) key = (actorType, actorId);
		if (mRunners.TryGetValue(key, out var value))
		{
			mRunners.Remove(key);
			value.Abort();
		}
	}

	public bool IsRunning(long actorId, HomeCharacterType actorType)
	{
		return mRunners.ContainsKey((actorType, actorId));
	}

	private HomeNavigatorRunner CreateRunner(long actorId, HomeCharacterType actorType, float moveSpeed)
	{
		if (!mHostRegistry.TryGetExecutionHost(actorType, actorId, out var host))
		{
			return null;
		}
		HomeRuntimeBindingSnapshot snapshot = mCacheService.GetSnapshot(host.BindingProfile);
		return new HomeNavigatorRunner(host, snapshot, moveSpeed);
	}
}
}
