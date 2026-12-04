// Original current client body; see current-entity-map-views source receipt.
using Object = UnityEngine.Object;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityViews;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeTerrain.Common;
using UnityEngine;

using Zjcs.Official.World.Map13GridVisibility;
namespace Zjcs.Official.EntityMapViews
{
public class ECSpineShallowEffectStaticView : ECViewBase
{
	[SerializeField]
	private Transform mTargetTransform;

	[SerializeField]
	private Component mMonsterLoader;

	[SerializeField]
	private AppearanceRendererLite mAppearanceRendererLite;

	[SerializeField]
	private bool mAutoTransform;

	private SpineShallowController mSpineShallowController;

	public IMapMovementContainer MyContainerHandler { get; set; }

	protected override void Load()
	{
		base.Load();
		Init();
		if ((Object)(object)mMonsterLoader != (Object)null)
		{
			((IMonsterModelLifetime)mMonsterLoader).OnMonsterPreUnload += MMonsterLoader_OnMonsterPreUnload;
		}
	}

	private void MMonsterLoader_OnMonsterPreUnload()
	{
		ReleaseController();
	}

	protected override void Unload()
	{
		ReleaseController();
		if ((Object)(object)mMonsterLoader != (Object)null)
		{
			((IMonsterModelLifetime)mMonsterLoader).OnMonsterPreUnload -= MMonsterLoader_OnMonsterPreUnload;
		}
		base.Unload();
	}

	private void ReleaseController()
	{
		mSpineShallowController?.Release();
		mSpineShallowController = null;
	}

	private void Init()
	{
		AppearanceRendererLite appearanceRendererLite = (((Object)(object)mAppearanceRendererLite == (Object)null) ? mOwner.GetComponentInChildren<AppearanceRendererLite>(true) : mAppearanceRendererLite);
		if (!((Object)(object)appearanceRendererLite == (Object)null))
		{
			Transform transform = (((Object)(object)mTargetTransform == (Object)null) ? mOwner.transform.parent : mTargetTransform);
			mSpineShallowController = new SpineShallowController(transform, MyContainerHandler, appearanceRendererLite.GetIndependentMaterials(), mAutoTransform);
			mSpineShallowController.Update();
		}
	}
}

}
