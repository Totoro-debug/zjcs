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
using UnityEngine.Rendering;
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
public sealed class HomeActorRenderStateController
{
	private readonly Renderer mRenderer;

	private readonly SortingGroup mSortingGroup;

	private bool mHasOverride;

	private string mPreviousSortingLayerName;

	private int mPreviousSortingOrder;

	public HomeActorRenderStateController(SortingGroup sortingGroup, Renderer renderer)
	{
		mSortingGroup = sortingGroup;
		mRenderer = renderer;
	}

	public bool TryApply(HomeActorRenderState renderState)
	{
		if (!renderState.IsValid)
		{
			return false;
		}
		Clear();
		CaptureCurrentRenderState();
		ApplySortingState(renderState.SortingLayerName, renderState.SortingOrder);
		mHasOverride = true;
		return true;
	}

	public void Clear()
	{
		if (mHasOverride)
		{
			ApplySortingState(mPreviousSortingLayerName, mPreviousSortingOrder);
			mHasOverride = false;
		}
	}

	private void CaptureCurrentRenderState()
	{
		if ((Object)(object)mSortingGroup != (Object)null)
		{
			mPreviousSortingLayerName = mSortingGroup.sortingLayerName;
			mPreviousSortingOrder = mSortingGroup.sortingOrder;
		}
		else if ((Object)(object)mRenderer != (Object)null)
		{
			mPreviousSortingLayerName = mRenderer.sortingLayerName;
			mPreviousSortingOrder = mRenderer.sortingOrder;
		}
		else
		{
			mPreviousSortingLayerName = string.Empty;
			mPreviousSortingOrder = 0;
		}
	}

	private void ApplySortingState(string sortingLayerName, int sortingOrder)
	{
		if ((Object)(object)mSortingGroup != (Object)null)
		{
			if (!string.IsNullOrEmpty(sortingLayerName))
			{
				mSortingGroup.sortingLayerName = sortingLayerName;
			}
			mSortingGroup.sortingOrder = sortingOrder;
		}
		else if ((Object)(object)mRenderer != (Object)null)
		{
			if (!string.IsNullOrEmpty(sortingLayerName))
			{
				mRenderer.sortingLayerName = sortingLayerName;
			}
			mRenderer.sortingOrder = sortingOrder;
		}
	}
}
}
