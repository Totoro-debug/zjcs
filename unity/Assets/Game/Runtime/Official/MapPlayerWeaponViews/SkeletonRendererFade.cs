// Complete selected original body; see current map-player-weapon-views receipt.
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StorySourceFade;
using Spine.Unity;
using Object = UnityEngine.Object;
using UnityEngine;

namespace Zjcs.Official.MapPlayerWeaponViews
{
public class SkeletonRendererFade : CustomRendererFade
{
	[SerializeField]
	private SkeletonRenderer mSkeletonRenderer;

	private ISkeletonComponent mSkeletonComponent;

	private float mAlpha;

	private void Awake()
	{
		mSkeletonComponent = (ISkeletonComponent)(object)mSkeletonRenderer;
	}

	public override void SetAlpha(float alpha)
	{
		mAlpha = alpha;
		if (mSkeletonComponent != null && mSkeletonComponent.Skeleton != null)
		{
			mSkeletonComponent.Skeleton.A = mAlpha;
		}
		((Component)this).gameObject.SetActive(mAlpha > 0f);
	}

	public void SetSkeletonRenderer(ISkeletonComponent skeletonComponent)
	{
		mSkeletonComponent = skeletonComponent;
		SetAlpha(mAlpha);
	}
}

}
