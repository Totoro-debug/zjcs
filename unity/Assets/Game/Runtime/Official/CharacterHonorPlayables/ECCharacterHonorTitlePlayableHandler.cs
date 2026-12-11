// Complete selected original current source class; explicit shared-state and resource boundaries.
namespace Zjcs.Official.CharacterHonorPlayables
{
using Object=UnityEngine.Object;
using Zjcs.Official.CharacterAppearPlayables;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityViewPlayables;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryPlayableManager;
using Zjcs.Official.StorySourceFade;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.WorldPlayerInput;
using GAction=Zjcs.Official.ProfessionUI.GAction;
using System;
using UnityEngine;

[System.Serializable]
public class ECCharacterHonorTitlePlayableHandler : ECPlayableBaseHandler
{
	private ECHonorTitlePlayableProviderView mHonorTitlePlayableProviderView;

	private IDisposable mEventDisposable;

	private ActionAgentComponentData mActionAgentComponent;

	private bool mIsListen;

	private MyPlayable mPlayable;

	private bool mIsVisible;

	private bool mIsNeedPlayEnter;

	private IEntityFadeAnimationSupporter mFadeAnimationSupporter;

	private IHonorTitleState State { get; set; }

	public override void Init(IECPlayableSupporter ecPlayableSupporterView, IServiceProvider serviceProvider)
	{
		base.Init(ecPlayableSupporterView, serviceProvider);
		State = (IHonorTitleState)ServiceProvider.GetService(typeof(IHonorTitleState)) ?? throw new InvalidOperationException("Bind the original honor-title state.");
		mHonorTitlePlayableProviderView = mECPlayableSupporterView.GetECView<ECHonorTitlePlayableProviderView>();
		mActionAgentComponent = mECPlayableSupporterView.GetComponent<ActionAgentComponentData>();
		ICharacterAppearState component = mECPlayableSupporterView.GetComponent<ICharacterAppearState>();
		mIsVisible = false;
		mFadeAnimationSupporter = ecPlayableSupporterView.EntityFadeAnimationSupporter;
		mFadeAnimationSupporter.AddOnFadeInCompletedEvent(FadeInCompleted);
		mFadeAnimationSupporter.AddOnFadeOutStartEvent(FadeOutStart);
		mIsNeedPlayEnter = mECPlayableSupporterView.IsNewEntity || component.PlayerId == State.MainPlayerId;
		if (!mHonorTitlePlayableProviderView.IsLoaded)
		{
			mEventDisposable = mHonorTitlePlayableProviderView.OnPlayableAssetLoaded.Subscribe(OnPlayableAssetLoaded);
		}
		else
		{
			AddActionAgentListen();
		}
	}

	public void FadeInCompleted()
	{
		mIsVisible = true;
		TryPlayEnterHonorTitlePlayable();
	}

	public void FadeOutStart()
	{
		mIsVisible = false;
		StopPlayable();
		base.Invisible();
	}

	public override void Release()
	{
		mEventDisposable?.Dispose();
		RemoveActionListen();
		StopPlayable();
		mFadeAnimationSupporter.RemoveOnFadeInCompletedEvent(Visible);
		mFadeAnimationSupporter.RemoveOnFadeOutStartEvent(FadeOutStart);
		base.Release();
	}

	private void OnPlayableAssetLoaded()
	{
		AddActionAgentListen();
		TryPlayEnterHonorTitlePlayable();
	}

	private void TryPlayEnterHonorTitlePlayable()
	{
		if (mIsVisible && mIsNeedPlayEnter && mHonorTitlePlayableProviderView.IsLoaded)
		{
			mIsNeedPlayEnter = false;
			PlayHonorTitlePlayable();
		}
	}

	private void PlayHonorTitlePlayable()
	{
		StopPlayable();
		GameObject honorTitlePlayable = mHonorTitlePlayableProviderView.HonorTitlePlayable;
		if (!((Object)(object)honorTitlePlayable == (Object)null))
		{
			GameObject source = mECPlayableSupporterView.Source;
			mPlayable = mECPlayableSupporterView.PlayPlayable(honorTitlePlayable, source, source);
		}
	}

	private void AddActionAgentListen()
	{
		if (!mIsListen)
		{
			mActionAgentComponent.EndEvent += ActionAgent_OnEnd;
			mActionAgentComponent.StartEvent += ActionAgent_OnStart;
			mIsListen = true;
		}
	}

	private void RemoveActionListen()
	{
		if (mIsListen)
		{
			mActionAgentComponent.EndEvent -= ActionAgent_OnEnd;
			mActionAgentComponent.StartEvent -= ActionAgent_OnStart;
			mIsListen = false;
		}
	}

	private void StopPlayable()
	{
		if (!((Object)(object)mPlayable == (Object)null))
		{
			mPlayable.Stop();
			mPlayable = null;
		}
	}

	private void ActionAgent_OnEnd(ActionAgentComponentData actionAgent, ActionAgentActionData action)
	{
		if (CheckTransferAction(action))
		{
			PlayHonorTitlePlayable();
		}
	}

	private void ActionAgent_OnStart(ActionAgentComponentData actionAgent, ActionAgentActionData action)
	{
		if (CheckTransferAction(action))
		{
			StopPlayable();
		}
	}

	private bool CheckTransferAction(ActionAgentActionData action)
	{
		if (action.ActionType != ActionType.WorldTransfer || State.ActionClassId(action) == State.WorldFastTransferActionId)
		{
			return false;
		}
		return true;
	}
}

}
