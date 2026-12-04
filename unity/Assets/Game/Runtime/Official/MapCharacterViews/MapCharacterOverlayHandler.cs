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
public class MapCharacterOverlayHandler
{
	private Action<MyGridTransform, Pos2d> mOnPosUpdated;

	private MyGridTransform mGridTransform;

	private IMapScreenPlayerOptimizer mScreenPlayerOptimizer;

	public void OnStart(MyGridTransform myGridTransform, IMapScreenPlayerOptimizer screenPlayerOptimizer)
	{
		if (mOnPosUpdated == null)
		{
			mOnPosUpdated = OnPosUpdated;
		}
		mScreenPlayerOptimizer = screenPlayerOptimizer;
		myGridTransform.OnPosUpdated += mOnPosUpdated;
		if (myGridTransform.Component != null)
		{
			OnPosUpdated(myGridTransform, myGridTransform.Pos);
		}
		mGridTransform = myGridTransform;
	}

	public void OnEnd()
	{
		if ((Object)(object)mGridTransform != (Object)null)
		{
			mGridTransform.OnPosUpdated -= mOnPosUpdated;
		}
	}

	private void OnPosUpdated(MyGridTransform gridTransform, Pos2d prePos)
	{
		mScreenPlayerOptimizer.DirtyGrid(gridTransform.Pos);
	}
}
}
