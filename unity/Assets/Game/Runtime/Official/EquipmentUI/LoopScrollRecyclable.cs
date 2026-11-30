using Object = UnityEngine.Object;
namespace Zjcs.Official.EquipmentUI
{
using UnityEngine;
using UnityEngine.UI;

[RequireComponent(typeof(LoopScrollRectBase))]
public class LoopScrollRecyclable : MonoBehaviour
{
	private Transform mPoolTrans;

	private LoopScrollRectBase mLoopScrollRect;

	protected LoopScrollRectBase LoopScrollRect
	{
		get
		{
			if ((Object)(object)mLoopScrollRect == (Object)null)
			{
				mLoopScrollRect = ((Component)this).GetComponent<LoopScrollRectBase>();
			}
			return mLoopScrollRect;
		}
	}

	private void OnEnable()
	{
		if ((Object)null == (Object)(object)mPoolTrans)
		{
			mPoolTrans = LoopScrollRect.prefabSource?.GetPoolRoot();
		}
	}

	private void OnDisable()
	{
		RecycleResource();
	}

	private void RecycleResource()
	{
		LoopScrollRectBase loopScrollRect = LoopScrollRect;
		if ((Object)(object)loopScrollRect != (Object)null)
		{
			RecycleItems((Transform)(object)loopScrollRect.content);
			RecycleItems(mPoolTrans);
		}
	}

	private void RecycleItems(Transform root)
	{

		if ((Object)(object)root == (Object)null)
		{
			return;
		}
		foreach (Transform item in root)
		{
			((Component)item).GetComponent<ILoopScrollItemRecyclable>()?.OnRecycle();
		}
	}
}

}
