// Current original implementation; service injection and the shared fade boundary are explicit.
using Object = UnityEngine.Object;
using Zjcs.Official.StorySourceFade;
using Zjcs.Official.StoryAnimation;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.BattleMaterialPlayables;
using Zjcs.Official.EntityMapViews;
using System;
using System.Collections.Generic;
using Spine.Unity;
using UnityEngine;

namespace Zjcs.Official.MapMonsterLoading
{
public class MapMonsterLoader : MonoBehaviour, IMonsterModelLifetime
{
	public SpriteRendererList SpriteRendererList;

	public Transform Slot;

	public GameObject ShadowPrefab;

	[SerializeField]
	private Transform mShadowSlot;

	[SerializeField]
	private List<BaseSkeletonFollower> mSkeletonFollower;

	private List<SpriteRenderer> mSprites = new List<SpriteRenderer>();

	private int mMonsterId;

	private GameObject mMonsterGo;

	private GameObject mShadowGo;

	private IMapMonsterLoadHandler MapMonsterLoadHandler { get; set; }
	private Func<SkeletonRenderer, NativeActorFadeRenderer> fadeRenderer;

	public void Configure(IMapMonsterLoadHandler handler, Func<SkeletonRenderer, NativeActorFadeRenderer> bindFadeRenderer)
	{
		MapMonsterLoadHandler = handler ?? throw new ArgumentNullException(nameof(handler));
		fadeRenderer = bindFadeRenderer ?? throw new ArgumentNullException(nameof(bindFadeRenderer));
	}

	private Transform mUseShadowSlot
	{
		get
		{
			if (!((Object)(object)mShadowSlot != (Object)null))
			{
				return ((Component)this).transform;
			}
			return mShadowSlot;
		}
	}

	public event Action OnMonsterPreUnload;

	public void Load(int monsterId)
	{
		//IL_004f: Unknown result type (might be due to invalid IL or missing references)
		Clear();
		mMonsterId = monsterId;
		if (mMonsterId <= 0)
		{
			return;
		}
		mMonsterGo = MapMonsterLoadHandler.BorrowMonster(mMonsterId, Slot, autoActive: true);
		if ((Object)(object)mMonsterGo == (Object)null)
		{
			return;
		}
		mMonsterGo.transform.localPosition = Vector3.zero;
		SkeletonRenderer component = mMonsterGo.GetComponent<SkeletonRenderer>();
		AnimationController componentInParent = ((Component)this).GetComponentInParent<AnimationController>();
		componentInParent.myAnimator = mMonsterGo.GetComponent<Animator>();
		componentInParent.Init();
		SpriteRendererList.SkeletonRenderer = fadeRenderer(component);
		if (component.skeleton.FindBone("shadow") != null && (Object)(object)ShadowPrefab != (Object)null)
		{
			mShadowGo = MapMonsterLoadHandler.BorrowShadow(ShadowPrefab, mUseShadowSlot, autoActive: true);
			SkeletonRendererFollower component2 = mShadowGo.GetComponent<SkeletonRendererFollower>();
			component2.InitFollowTarget(((Component)component).gameObject);
			component2.Initialize();
			mShadowGo.GetComponentsInChildren<SpriteRenderer>(mSprites);
			SpriteRendererList.AddSprites(mSprites);
		}
		MeshMaterialProperty componentInParent2 = ((Component)this).GetComponentInParent<MeshMaterialProperty>();
		if ((Object)(object)componentInParent2 != (Object)null)
		{
			componentInParent2.SetAppearanceTarget(mMonsterGo);
		}
		foreach (BaseSkeletonFollower item in mSkeletonFollower)
		{
			item.InitFollowTarget(((Component)component).gameObject);
			item.Initialize();
		}
	}

	public void Release()
	{
		Clear();
	}

	private void Clear()
	{
		OnMonsterPreUnload?.Invoke();
		SpriteRendererList.RemoveSprites(mSprites);
		mSprites.Clear();
		ClearSkeletonFollower();
		ReturnMonster();
		ReturnShadow();
		mMonsterId = 0;
	}

	private void ClearSkeletonFollower()
	{
		foreach (BaseSkeletonFollower item in mSkeletonFollower)
		{
			item.Clear();
		}
	}

	private void ReturnMonster()
	{
		if (!((Object)(object)mMonsterGo == (Object)null))
		{
			if (mMonsterId <= 0)
			{
				Object.Destroy((Object)(object)mMonsterGo);
				mMonsterGo = null;
			}
			else
			{
				MapMonsterLoadHandler.ReturnMonster(mMonsterId, mMonsterGo);
				mMonsterGo = null;
			}
		}
	}

	private void ReturnShadow()
	{
		if (!((Object)(object)mShadowGo == (Object)null))
		{
			if (mMonsterId <= 0)
			{
				Object.Destroy((Object)(object)mShadowGo);
				mShadowGo = null;
			}
			else
			{
				MapMonsterLoadHandler.ReturnShadow(ShadowPrefab, mShadowGo);
				mShadowGo = null;
			}
		}
	}
}

}
