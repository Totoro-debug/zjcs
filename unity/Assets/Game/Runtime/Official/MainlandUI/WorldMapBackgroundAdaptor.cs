// Fixed source current source; source math, serialized fields and update order retained.
using UnityEngine;
using UnityEngine.EventSystems;
using Object = UnityEngine.Object;
namespace Zjcs.Official.MainlandUI
{
[ExecuteAlways]
public class WorldMapBackgroundAdaptor : UIBehaviour
{
	[SerializeField]
	private RectTransform mTarget;

	[SerializeField]
	private float mRatio;

	protected override void OnEnable()
	{
		base.OnEnable();
		Refresh();
	}

	protected override void OnRectTransformDimensionsChange()
	{
		base.OnRectTransformDimensionsChange();
		Refresh();
	}

	private void Refresh()
	{



		if (!((Object)(object)mTarget == (Object)null))
		{
			Rect rect = ((RectTransform)((Component)this).transform).rect;
			float height = rect.height;
			float num = height * mRatio;
			mTarget.SetSizeWithCurrentAnchors((RectTransform.Axis)1, height);
			mTarget.SetSizeWithCurrentAnchors((RectTransform.Axis)0, num);
		}
	}
}
}
