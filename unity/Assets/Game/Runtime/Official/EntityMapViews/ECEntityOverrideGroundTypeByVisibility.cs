// Original current client body; see current-entity-map-views source receipt.
using Object = UnityEngine.Object;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityViews;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeTerrain.Common;
using System.Collections.Generic;
using UnityEngine;

using Zjcs.Official.World.Map13GridVisibility;
namespace Zjcs.Official.EntityMapViews
{
public class ECEntityOverrideGroundTypeByVisibility : ECViewBase
{
	[SerializeField]
	private List<GridTransformComponentBodyPosInfo> mIsShowComponentBodyPosInfos;

	private IEntityGroundVisibilityData mGridTransformComponent;

	protected override void Load()
	{
		base.Load();
		mGridTransformComponent = GetComponent<IEntityGroundVisibilityData>();
		mClientVisibilitySupporter.OnVisibleUpdate += MClientVisibilitySupporter_OnVisibleUpdate;
		UpdateGround();
	}

	private void MClientVisibilitySupporter_OnVisibleUpdate()
	{
		UpdateGround();
	}

	private void UpdateGround()
	{
		mGridTransformComponent.GetBodyRange();
		if (mClientVisibilitySupporter.IsVisible)
		{
			foreach (GridTransformComponentBodyPosInfo mIsShowComponentBodyPosInfo in mIsShowComponentBodyPosInfos)
			{
				mGridTransformComponent.OverrideBodyGridData(mIsShowComponentBodyPosInfo.Pos, mIsShowComponentBodyPosInfo);
			}
			return;
		}
		foreach (GridTransformComponentBodyPosInfo mIsShowComponentBodyPosInfo2 in mIsShowComponentBodyPosInfos)
		{
			mGridTransformComponent.RevertBodyGridData(mIsShowComponentBodyPosInfo2.Pos);
		}
	}

	protected override void Unload()
	{
		mClientVisibilitySupporter.OnVisibleUpdate -= MClientVisibilitySupporter_OnVisibleUpdate;
		base.Unload();
	}
}

}
