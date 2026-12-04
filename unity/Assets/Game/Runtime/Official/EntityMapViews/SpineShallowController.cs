// Original current client body; see current-entity-map-views source receipt.
using Object = UnityEngine.Object;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityViews;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeTerrain.Common;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

using Zjcs.Official.World.Map13GridVisibility;
namespace Zjcs.Official.EntityMapViews
{
public class SpineShallowController
{
	private const string kFORDINGShaderKeyword = "_FORDING";

	private MovementSensor mStandingGroundSensor;

	private readonly IEnumerable<Material> mMaterials;

	private SpineShallowController()
	{
	}

	public SpineShallowController(Transform transform, IMapMovementContainer myContainerHandler, IEnumerable<Material> materials, bool autoTransform = false)
	{
		if (!((Object)(object)transform == (Object)null))
		{
			mMaterials = materials;
			mStandingGroundSensor = new MovementSensor(transform, myContainerHandler, autoTransform);
			mStandingGroundSensor.BindStandingGroundChanged(OnStandingGroundChanged);
		}
	}

	public void Update()
	{
		mStandingGroundSensor?.Update();
	}

	private void OnStandingGroundChanged(GroundType groundType)
	{
		SetShallowEffect(groundType == GroundType.Shallow || groundType == GroundType.Water);
	}

	private void SetShallowEffect(bool isOn)
	{
		//IL_00d6: Unknown result type (might be due to invalid IL or missing references)
		//IL_00db: Unknown result type (might be due to invalid IL or missing references)
		string value = "";
		foreach (Material mMaterial in mMaterials)
		{
			if ((Object)(object)mMaterial == (Object)null)
			{
				if (string.IsNullOrEmpty(value))
				{
					AppearanceRendererLite componentInChildren = mStandingGroundSensor.Owner.GetComponentInChildren<AppearanceRendererLite>();
					value = (((Object)(object)componentInChildren != (Object)null) ? ((Object)((Component)componentInChildren).gameObject).name : "Is NUll");
				}
				UnityEngine.Debug.LogError("Official playable diagnostic");
			}
			else
			{
				LocalKeyword val = new LocalKeyword(mMaterial.shader, "_FORDING");
				mMaterial.SetKeyword(val, isOn);
			}
		}
	}

	public void Release()
	{
		SetShallowEffect(isOn: false);
	}
}

}
