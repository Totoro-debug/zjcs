// Complete selected original client source; see current map-character-effects receipt.
using Object = UnityEngine.Object;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.EntityMapViews;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.StoryPlayableManager;
using Zjcs.Official.CombatAppearance;
using Zjcs.Official.World.NativeTerrain.Common;
using IMyEntityStartPostEventReceiver = Zjcs.Official.EntityLifecycle.IMyEntityStartPostEventReceiver;
using IMyEntityRemovePreEventReceiver = Zjcs.Official.EntityLifecycle.IMyEntityRemovePreEventReceiver;
using System.Collections.Generic;
using UnityEngine;

namespace Zjcs.Official.MapCharacterEffects
{
[System.Serializable]
public class ECCharacterShallowEffectView : ECViewBase, IUpdatable
{
	[SerializeField]
	private AppearanceRenderer mAppearanceRenderer;

	[SerializeField]
	private bool mAutoTransform;

	private SpineShallowController mSpineShallowController;

	private IEnumerable<Material> mMaterials;

	private Transform mMyEntityTransform;

	public IMapMovementContainer MyContainerHandler { get; set; }

	protected override void Load()
	{
		MyEntity componentInParent = mOwner.GetComponentInParent<MyEntity>(true);
		mMyEntityTransform = ((Component)componentInParent).transform;
		mAppearanceRenderer.OnGetUpdatedSharedMaterialsEvent += OnGetUpdatedSharedMaterials;
	}

	protected override void Unload()
	{
		mAppearanceRenderer.OnGetUpdatedSharedMaterialsEvent -= OnGetUpdatedSharedMaterials;
		ReleaseController();
		mMaterials = null;
	}

	void IUpdatable.Update()
	{
		if (mSpineShallowController == null)
		{
			if (mMaterials == null)
			{
				return;
			}
			mSpineShallowController = new SpineShallowController(mMyEntityTransform, MyContainerHandler, mMaterials, mAutoTransform);
		}
		mSpineShallowController.Update();
	}

	private void OnGetUpdatedSharedMaterials(IEnumerable<Material> materials)
	{
		ReleaseController();
		mMaterials = materials;
	}

	private void ReleaseController()
	{
		mSpineShallowController?.Release();
		mSpineShallowController = null;
	}
}
}
