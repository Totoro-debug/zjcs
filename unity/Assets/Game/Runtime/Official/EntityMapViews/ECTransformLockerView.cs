// Original current client body; see current-entity-map-views source receipt.
using Object = UnityEngine.Object;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityViews;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeTerrain.Common;
using System;
using UnityEngine;

using Zjcs.Official.World.Map13GridVisibility;
namespace Zjcs.Official.EntityMapViews
{
public class ECTransformLockerView : ECViewBase
{
	[SerializeField]
	private Transform mLockTransform;

	private MyTransform mMyTransform;

	private Transform mTransform;

	protected override void Load()
	{
		base.Load();
		mMyTransform = ((Component)mOwner.transform.parent).GetComponent<MyTransform>();
		if ((Object)(object)mMyTransform == (Object)null)
		{
			UnityEngine.Debug.LogError("Official playable diagnostic");
		}
		else
		{
			mTransform = mOwner.transform.parent;
			mMyTransform.OnRotUpdated += MyTransform_OnRotUpdated;
			mMyTransform.OnScaleUpdated += MyTransform_OnScaleUpdated;
			UpdateRot();
			UpdateScale();
		}
	}

	protected override void Unload()
	{
		base.Unload();
		if ((Object)(object)mMyTransform != (Object)null)
		{
			mMyTransform.OnRotUpdated -= MyTransform_OnRotUpdated;
			mMyTransform.OnScaleUpdated -= MyTransform_OnScaleUpdated;
		}
	}

	private void MyTransform_OnRotUpdated(MyTransform ts)
	{
		UpdateRot();
	}

	private void MyTransform_OnScaleUpdated(MyTransform obj)
	{
		UpdateScale();
	}

	private void UpdateScale()
	{
		//IL_0006: Unknown result type (might be due to invalid IL or missing references)
		//IL_000b: Unknown result type (might be due to invalid IL or missing references)
		//IL_000c: Unknown result type (might be due to invalid IL or missing references)
		//IL_0018: Unknown result type (might be due to invalid IL or missing references)
		//IL_0039: Unknown result type (might be due to invalid IL or missing references)
		//IL_0045: Unknown result type (might be due to invalid IL or missing references)
		//IL_002d: Unknown result type (might be due to invalid IL or missing references)
		//IL_0066: Unknown result type (might be due to invalid IL or missing references)
		//IL_0072: Unknown result type (might be due to invalid IL or missing references)
		//IL_005a: Unknown result type (might be due to invalid IL or missing references)
		//IL_0099: Unknown result type (might be due to invalid IL or missing references)
		//IL_0087: Unknown result type (might be due to invalid IL or missing references)
		Vector3 localScale = mLockTransform.localScale;
		if (Math.Sign(localScale.x * mTransform.localScale.x) < 0)
		{
			localScale.x = 0f - localScale.x;
		}
		if (Math.Sign(localScale.y * mTransform.localScale.y) < 0)
		{
			localScale.y = 0f - localScale.y;
		}
		if (Math.Sign(localScale.z * mTransform.localScale.z) < 0)
		{
			localScale.z = 0f - localScale.z;
		}
		mLockTransform.localScale = localScale;
	}

	private void UpdateRot()
	{
		//IL_0015: Unknown result type (might be due to invalid IL or missing references)
		mLockTransform.rotation = Quaternion.Euler(0f, 0f, 0f);
	}
}

}
