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
[Serializable]
public class MyMapCharacterDataSupporter
{
	[SerializeField]
	private Component mMyIcon;

	[SerializeField]
	private GameObject mTeamLeaderGo;

	[SerializeField]
	private Transform mMeSupportSlot;

	[SerializeField]
	private AnimationController mAnimationController;

	[SerializeField]
	private PlayerAnimatorAppearance mPlayerAppearance;

	public Transform MeSupportSlot => mMeSupportSlot;

	public IMapCharacterIcon MyIcon => (IMapCharacterIcon)mMyIcon;

	public PlayerAnimatorAppearance PlayerAppearance => mPlayerAppearance;

	public void SetTeamLeaderGoActive(bool isActive)
	{
		if (!((Object)(object)mTeamLeaderGo == (Object)null) && mTeamLeaderGo.activeSelf != isActive)
		{
			mTeamLeaderGo.SetActive(isActive);
		}
	}

	public void AnimationControllerSetFloat(int uniqueKey, int paramKey, float paramValue, bool isEndResume)
	{
		if (!((Object)(object)mAnimationController == (Object)null))
		{
			mAnimationController.SetFloat(uniqueKey, paramKey, paramValue, isEndResume);
		}
	}
}
}
