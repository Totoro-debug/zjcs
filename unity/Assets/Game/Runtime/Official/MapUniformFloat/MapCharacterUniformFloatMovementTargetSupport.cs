using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.ProfessionUI;
using Object = UnityEngine.Object;
namespace Zjcs.Official.MapUniformFloat
{

[RequireComponent(typeof(IMyMapController))]
[DisallowMultipleComponent]
public class MapCharacterUniformFloatMovementTargetSupport : MonoBehaviour, IEntityUniformFloatMovementTarget
{
	[SerializeField]
	private ECViewDriver mECViewDriver;

	private ECCharacterUniformFloatMovementTargetView mMovementTargetView;

	public bool EntityEnted => mMovementTargetView?.EntityEnted ?? true;

	private void Start()
	{
		if (!((Object)(object)mECViewDriver == (Object)null))
		{
			mMovementTargetView = mECViewDriver.GetView<ECCharacterUniformFloatMovementTargetView>();
		}
	}

	public void FollowMove(Vector3 offset)
	{
		if (mMovementTargetView != null)
		{
			mMovementTargetView.FollowMove(offset);
		}
	}

	public void StopFollow()
	{
		if (mMovementTargetView != null)
		{
			mMovementTargetView.StopFollow();
		}
	}
}
}
