// Current original client body; see current-island-chick-views source receipt.
using Object = UnityEngine.Object;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityTransformViews;
using UnityEngine;

namespace Zjcs.Official.EntityMapViews
{
    public interface IEntityFocusPlayerContext { Vector3 MyCharacterWorldPosition { get; } }

public class ECEntityFoucsControllerView : ECViewBase
{
	private MyGridTransform mGridTransform;

	public IEntityFocusPlayerContext MapMyCharacterManager { get; set; }

	protected override void Load()
	{
		mGridTransform = mOwner.GetComponentInParent<MyGridTransform>();
	}

	public void SetEntityFocusPlayer()
	{
		//IL_001f: Unknown result type (might be due to invalid IL or missing references)
		//IL_002f: Unknown result type (might be due to invalid IL or missing references)
		//IL_0034: Unknown result type (might be due to invalid IL or missing references)
		//IL_0035: Unknown result type (might be due to invalid IL or missing references)
		if (!((Object)(object)mGridTransform == (Object)null))
		{
			Vector3 position = mOwner.transform.parent.position;
			Vector3 worldPos = MapMyCharacterManager.MyCharacterWorldPosition;
			bool? flipX = ECGridTransformView.GetFlipX(position, worldPos);
			if (flipX.HasValue)
			{
				mGridTransform.SetScaleByFlipX(flipX.Value);
			}
		}
	}

	public void RemoveEntityFocusPlayer()
	{
		if (!((Object)(object)mGridTransform == (Object)null))
		{
			mGridTransform.ResetScale();
		}
	}
}

}
