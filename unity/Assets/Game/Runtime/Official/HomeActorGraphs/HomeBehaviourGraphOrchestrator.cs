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
public sealed class HomeBehaviourGraphOrchestrator
{
	private readonly HomeActorBlackboard mBlackboard;

	private readonly HomeDecisionGraph mDecisionGraph;

	private readonly IHomeBehaviourServiceCenter mServiceCenter;

	private HomeActionGraphRunner mActionRunner;

	private HomeActionGraph mCurrentActionGraph;

	private HomeDecisionGraphRunner mDecisionRunner;

	private readonly Func<AssetGuidProxy<ScriptableObject>, HomeActionGraph> mActionGraphResolver;

	private readonly Action<string, BehaviourActTiming, bool> mBehaviourNotify;

	private string mActiveNotifyBehaviourId = string.Empty;

	private int mConsecutiveDecisionFailures;

	private int mDecisionCooldownTicks;

	public HomeBehaviourGraphPhase Phase { get; private set; }

	public HomeGraphNodeRuntimeStateStore DecisionRuntimeStateStore { get; } = new HomeGraphNodeRuntimeStateStore();

	public HomeGraphNodeRuntimeStateStore ActionRuntimeStateStore { get; } = new HomeGraphNodeRuntimeStateStore();

	public bool IsRunning => Phase != HomeBehaviourGraphPhase.Idle;

	public HomeBehaviourGraphOrchestrator(HomeDecisionGraph decisionGraph, HomeActorBlackboard blackboard, IHomeBehaviourServiceCenter serviceCenter, Func<AssetGuidProxy<ScriptableObject>, HomeActionGraph> actionGraphResolver, Action<string, BehaviourActTiming, bool> behaviourNotify = null)
	{
		mDecisionGraph = decisionGraph;
		mBlackboard = blackboard;
		mServiceCenter = serviceCenter;
		mActionGraphResolver = actionGraphResolver;
		mBehaviourNotify = behaviourNotify;
	}

	public bool Start()
	{
		if ((Object)(object)mDecisionGraph == (Object)null)
		{
			Phase = HomeBehaviourGraphPhase.Idle;
			return false;
		}
		StopActionRunner();
		mActionRunner = null;
		mCurrentActionGraph = null;
		mBlackboard.IsCurrentActionImmediateEntry = false;
		mBlackboard.IsCurrentActionForceFinishing = false;
		mBlackboard.ClearForcedNextBehaviour();
		mConsecutiveDecisionFailures = 0;
		mDecisionCooldownTicks = 0;
		EnsureDecisionRunner();
		StartDecisionRound();
		return true;
	}

	public HomeGraphNodeStatus Tick()
	{
		return Phase switch
		{
			HomeBehaviourGraphPhase.RunningDecision => TickDecision(),
			HomeBehaviourGraphPhase.RunningAction => TickAction(),
			_ => HomeGraphNodeStatus.Failure,
		};
	}

	public void Stop()
	{
		if (Phase == HomeBehaviourGraphPhase.RunningAction)
		{
			NotifyPlayerBehaviourExit();
			StopActionRunner();
		}
		else if (Phase == HomeBehaviourGraphPhase.RunningDecision)
		{
			mDecisionRunner?.Stop();
		}
		DecisionRuntimeStateStore.ClearAll();
		mBlackboard.ClearCurrentActionPlan();
		mBlackboard.ClearForcedNextBehaviour();
		Phase = HomeBehaviourGraphPhase.Idle;
		mActionRunner = null;
		mCurrentActionGraph = null;
	}

	public void Abort()
	{
		if (Phase == HomeBehaviourGraphPhase.RunningAction)
		{
			NotifyPlayerBehaviourExit();
			AbortActionRunner();
		}
		else if (Phase == HomeBehaviourGraphPhase.RunningDecision)
		{
			AbortDecisionRunner();
		}
		DecisionRuntimeStateStore.ClearAll();
		mBlackboard.ClearCurrentActionPlan();
		mBlackboard.ClearForcedNextBehaviour();
		Phase = HomeBehaviourGraphPhase.Idle;
		mActionRunner = null;
		mCurrentActionGraph = null;
	}

	public bool ForceSwitchToBehaviour(string behaviourId, HomeForceSwitchMode mode = HomeForceSwitchMode.Immediate)
	{
		string failureReason;
		return TryForceSwitchToBehaviour(behaviourId, mode, out failureReason);
	}

	public void ForceFinishBehaviour(string behaviourId)
	{
		if (Phase == HomeBehaviourGraphPhase.RunningAction && mActionRunner != null && mBlackboard.SelectedBehaviourId == behaviourId)
		{
			mBlackboard.IsCurrentActionForceFinishing = true;
		}
	}

	public void RestartWithImmediateEntry()
	{
		Abort();
		mBlackboard.IsFirstBehaviourPending = true;
		Start();
	}

	private bool TryForceSwitchToBehaviour(string behaviourId, HomeForceSwitchMode mode, out string failureReason)
	{
		failureReason = string.Empty;
		if (string.IsNullOrEmpty(behaviourId))
		{
			failureReason = "BehaviourId 为空。";
			return false;
		}
		if (!mBlackboard.BehaviourCatalog.TryGetDefinition(behaviourId, out var _))
		{
			failureReason = "BehaviourId:" + behaviourId + " 在行为目录中未找到定义。";

			Debug.LogWarning("Official HomeBehaviourGraphOrchestrator.TryForceSwitchToBehaviour");
			return false;
		}
		mBlackboard.SetForcedNextBehaviour(behaviourId);
		if (mode == HomeForceSwitchMode.FinishCurrentAction && Phase == HomeBehaviourGraphPhase.RunningAction && mActionRunner != null)
		{
			mBlackboard.IsCurrentActionForceFinishing = true;
		}
		else
		{
			if (Phase == HomeBehaviourGraphPhase.RunningAction)
			{
				NotifyPlayerBehaviourExit();
				AbortActionRunner();
				mActionRunner = null;
				mCurrentActionGraph = null;
			}
			else if (Phase == HomeBehaviourGraphPhase.RunningDecision)
			{
				AbortDecisionRunner();
			}
			mBlackboard.ClearCurrentActionPlan();
			StartDecisionRound();
		}
		return true;
	}

	private HomeGraphNodeStatus TickDecision()
	{
		if (mDecisionCooldownTicks > 0)
		{
			mDecisionCooldownTicks--;
			return HomeGraphNodeStatus.Running;
		}
		switch (mDecisionRunner.Tick())
		{
		case HomeGraphNodeStatus.Running:
			return HomeGraphNodeStatus.Running;
		case HomeGraphNodeStatus.Success:
			if (TryStartActionFromPlan())
			{
				mConsecutiveDecisionFailures = 0;
				Phase = HomeBehaviourGraphPhase.RunningAction;
				return TickAction();
			}
			break;
		}
		mConsecutiveDecisionFailures++;
		mDecisionCooldownTicks = Math.Min(mConsecutiveDecisionFailures - 1, 30);
		StartDecisionRound();
		return HomeGraphNodeStatus.Running;
	}

	private HomeGraphNodeStatus TickAction()
	{
		if (mActionRunner == null)
		{
			StartDecisionRound();
			return HomeGraphNodeStatus.Running;
		}
		switch (mActionRunner.Tick())
		{
		case HomeGraphNodeStatus.Running:
			return HomeGraphNodeStatus.Running;
		default:
			mActionRunner.RollbackInterruptedPresentation();
			break;
		case HomeGraphNodeStatus.Success:
			break;
		}
		mBlackboard.ClearCurrentActionPlan();
		mActionRunner = null;
		mCurrentActionGraph = null;
		StartDecisionRound();
		return HomeGraphNodeStatus.Running;
	}

	private void EnsureDecisionRunner()
	{
		if (mDecisionRunner == null)
		{
			mDecisionRunner = new HomeDecisionGraphRunner(mDecisionGraph, mBlackboard, mServiceCenter, DecisionRuntimeStateStore);
		}
	}

	private void StartDecisionRound()
	{
		EnsureDecisionRunner();
		mDecisionRunner.Start();
		Phase = HomeBehaviourGraphPhase.RunningDecision;
	}

	private bool TryStartActionFromPlan()
	{
		AssetGuidProxy<ScriptableObject> selectedActionGraphProxy = mBlackboard.SelectedActionGraphProxy;
		if (selectedActionGraphProxy == null)
		{
			return false;
		}
		if (!TryResolveActionGraph(selectedActionGraphProxy, out var actionGraph))
		{
			return false;
		}
		mCurrentActionGraph = actionGraph;
		mActionRunner = new HomeActionGraphRunner(actionGraph, mBlackboard, mServiceCenter, ActionRuntimeStateStore);
		mActionRunner.Start();
		HomeBehaviourFrequencyLimiter.RecordSelection(mBlackboard, mBlackboard.SelectedFrequencyDay, mBlackboard.SelectedFrequencySegmentKey, mBlackboard.SelectedBehaviourId);
		mBlackboard.IsCurrentActionImmediateEntry = mBlackboard.IsFirstBehaviourPending;
		mBlackboard.IsFirstBehaviourPending = false;
		NotifyPlayerBehaviourEnter(mBlackboard.IsCurrentActionImmediateEntry);
		return true;
	}

	private bool TryResolveActionGraph(AssetGuidProxy<ScriptableObject> proxy, out HomeActionGraph actionGraph)
	{
		actionGraph = mActionGraphResolver?.Invoke(proxy);
		return (Object)(object)actionGraph != (Object)null;
	}

	private void StopActionRunner()
	{
		mActionRunner?.Stop();
	}

	private void AbortActionRunner()
	{
		mActionRunner?.Abort();
	}

	private void AbortDecisionRunner()
	{
		mDecisionRunner?.Abort();
	}

	private void NotifyPlayerBehaviourEnter(bool immediately)
	{
		if (mBehaviourNotify != null && mBlackboard.ActorType == HomeCharacterType.Player)
		{
			mActiveNotifyBehaviourId = mBlackboard.SelectedBehaviourId;
			mServiceCenter.HomeEnvironmentManager.CurrentPlayerBehaviour = mActiveNotifyBehaviourId;
			mBehaviourNotify(mActiveNotifyBehaviourId, BehaviourActTiming.EnterEnd, immediately);
		}
	}

	private void NotifyPlayerBehaviourExit()
	{
		if (mBehaviourNotify != null && mBlackboard.ActorType == HomeCharacterType.Player)
		{
			mBehaviourNotify(mActiveNotifyBehaviourId, BehaviourActTiming.ExitEnd, arg3: false);
			mActiveNotifyBehaviourId = string.Empty;
			mServiceCenter.HomeEnvironmentManager.CurrentPlayerBehaviour = string.Empty;
		}
	}
}
}
