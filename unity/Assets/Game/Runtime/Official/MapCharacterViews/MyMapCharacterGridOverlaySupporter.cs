// Complete selected official source; platform state and services are explicit.
using Object = UnityEngine.Object;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.StorySourceFade;
using Zjcs.Official.StoryAnimation;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.CombatAppearance;
using Zjcs.Official.MapRootViews;
using MapRegionStatus = Zjcs.Official.MapRootViews.MapRegionStatus;
using Zjcs.Official.World.NativeTerrain.Common;
using MyContainer = Zjcs.Official.EntityContainers.MyContainer;
using System;
using UnityEngine;

namespace Zjcs.Official.MapCharacterViews
{
public class MyMapCharacterGridOverlaySupporter
{
	private int mOrder;

	private Action mOnFadeCompleted;

	private Action mBaseOnFadeCompleted;

	private IEntityFadeAnimationBridge mEntityFadeAnimationBridge;

	public bool IsShow { get; private set; }

	private IEntityFadeAnimationSupporter EntityFadeAnimationSupporter => mEntityFadeAnimationBridge.EntityFadeAnimationSupporter;

	public MyMapCharacterGridOverlaySupporter(IEntityFadeAnimationBridge entityFadeAnimationBridge)
	{
		mEntityFadeAnimationBridge = entityFadeAnimationBridge;
		mBaseOnFadeCompleted = OnFadeCompleted;
	}

	public void FadeIn(Action onFadeCompleted)
	{
		IsShow = true;
		mOnFadeCompleted = onFadeCompleted;
		EntityFadeAnimationSupporter.FadeIn(-1f, hasEvent: true, 1);
		EntityFadeAnimationSupporter.AddOnFadeInCompletedEvent(mBaseOnFadeCompleted);
	}

	public void FadeOut()
	{
		IsShow = false;
		mOnFadeCompleted = null;
		EntityFadeAnimationSupporter.ImmediateFadeOut(hasEvent: true, 1);
		EntityFadeAnimationSupporter.RemoveOnFadeInCompletedEvent(mBaseOnFadeCompleted);
	}

	public void SetModelShowOrder(int order)
	{
		if (mOrder != order)
		{
			mOrder = order;
			Transform modelTransform = EntityFadeAnimationSupporter.ModelTransform;
			Vector3 localPosition = modelTransform.localPosition;
			localPosition.z = 0.05f * (float)order;
			modelTransform.localPosition = localPosition;
		}
	}

	public void OnFadeCompleted()
	{
		mOnFadeCompleted?.Invoke();
		if (!IsShow && EntityFadeAnimationSupporter.IsIn)
		{
			EntityFadeAnimationSupporter.ImmediateFadeOut(hasEvent: false, 1);
		}
	}
}
}
