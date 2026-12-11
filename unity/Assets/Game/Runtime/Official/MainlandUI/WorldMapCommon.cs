// Fixed source current source; source math, serialized fields and update order retained.
using UnityEngine;
using Object = UnityEngine.Object;
namespace Zjcs.Official.MainlandUI
{
public class WorldMapCommon : WorldMapBase
{
	[SerializeField]
	private CanvasRenderer mCullChecker;

	[SerializeField]
	private GameObject[] mCullGameObjects;

	private bool mAreGameObjectsCull;

	protected override void OnFocus()
	{
		base.OnFocus();
		SetGameObjectsCull(cull: false);
	}

	protected override void OnScalableScrollValueChanged(Vector2 value)
	{

		base.OnScalableScrollValueChanged(value);
		if (!mAreGameObjectsCull)
		{
			if (mCullChecker.cull)
			{
				SetGameObjectsCull(cull: true);
			}
		}
		else if (!mCullChecker.cull)
		{
			SetGameObjectsCull(cull: false);
		}
	}

	private void SetGameObjectsCull(bool cull)
	{
		GameObject[] array = mCullGameObjects;
		for (int i = 0; i < array.Length; i++)
		{
			array[i].SetActive(!cull);
		}
		mAreGameObjectsCull = cull;
	}
}
}
