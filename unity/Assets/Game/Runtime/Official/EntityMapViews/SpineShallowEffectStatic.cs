// Current original client body; see current-island-chick-views source receipt.
using Object = UnityEngine.Object;
using Zjcs.Official.ProfessionUI;
using System.Collections;
using UnityEngine;

namespace Zjcs.Official.EntityMapViews
{

[DisallowMultipleComponent]
public class SpineShallowEffectStatic : MonoBehaviour
{
	[SerializeField]
	private Transform mTargetTransform;

	[SerializeField]
	private bool mAutoTransform;

	private SpineShallowController mSpineShallowController;

	public IMapMovementContainer MyContainerHandler { private get; set; }

	private void OnEnable()
	{
		((MonoBehaviour)this).StartCoroutine(Init());
	}

	private void OnDisable()
	{
		mSpineShallowController?.Release();
		mSpineShallowController = null;
	}

	private IEnumerator Init()
	{
		while (mSpineShallowController == null)
		{
			AppearanceRendererLite componentInChildren = ((Component)((Component)this).transform).GetComponentInChildren<AppearanceRendererLite>(true);
			if ((Object)(object)componentInChildren == (Object)null)
			{
				yield return null;
				continue;
			}
			Transform transform = (((Object)(object)mTargetTransform == (Object)null) ? ((Component)this).transform : mTargetTransform);
			mSpineShallowController = new SpineShallowController(transform, MyContainerHandler, componentInChildren.GetIndependentMaterials(), mAutoTransform);
			mSpineShallowController.Update();
			break;
		}
	}
}

}
