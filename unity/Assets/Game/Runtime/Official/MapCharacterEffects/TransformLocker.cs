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
using System;
using UnityEngine;

namespace Zjcs.Official.MapCharacterEffects
{
public class TransformLocker : MonoBehaviour
{
	[SerializeField]
	private Transform mParentTransform;

	private MyTransform mMyTransform;

	private Transform mTransform;

	private void Awake()
	{
		if ((Object)(object)mParentTransform != (Object)null)
		{
			mTransform = mParentTransform;
		}
		else
		{
			mTransform = ((Component)this).transform.parent;
		}
	}

	private void Start()
	{
		mMyTransform = ((Component)this).GetComponentInParent<MyTransform>();
		mMyTransform.OnRotUpdated += MyTransform_OnRotUpdated;
		mMyTransform.OnScaleUpdated += MyTransform_OnScaleUpdated;
		UpdateRot();
		UpdateScale();
	}

	private void OnDestroy()
	{
		if ((bool)mMyTransform)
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
		Vector3 localScale = ((Component)this).transform.localScale;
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
		((Component)this).transform.localScale = localScale;
	}

	private void UpdateRot()
	{
		((Component)this).transform.rotation = Quaternion.Euler(0f, 0f, 0f);
	}
}
}
