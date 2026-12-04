// Complete current original implementation; see world-to-ui-followers receipt.
namespace Zjcs.Official.WorldToUI
{
using Zjcs.Official.ProfessionUI;
using Object=UnityEngine.Object;
using System;
using UnityEngine;

public class WorldToUIFollowerAttachment : MonoBehaviour
{
	private WorldToUIFollower mFollower;

	public Action OnUnbind;

	public WorldToUIFollower Follower => mFollower;

	public void BindFollower(WorldToUIFollower follower)
	{
		mFollower = follower;
		((Component)this).transform.localScale = Vector3.one;
	}

	public void UnbindFollower(bool needReverseUnbind = true)
	{
		if (((Object)(object)mFollower != (Object)null) & needReverseUnbind)
		{
			mFollower.UnregisterAttachment(this);
		}
		mFollower = null;
	}

	public void FireOnUnbind()
	{
		OnUnbind?.Invoke();
	}
}
}
