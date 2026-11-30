// Current official managed view; see current-battle-ec-views source receipt.
using Object = UnityEngine.Object;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.StoryFollowBone;
using Zjcs.Official.World.NativeTerrain.Common;
using UnityEngine;

namespace Zjcs.Official.BattleSkillPlayables
{
public class ApplyOnStopClearTrail : ApplyOnStop
{
	private TrailRenderer[] mTrailRenderers;

	protected override void HandleOnStop(MyPlayable playable)
	{
		if (mTrailRenderers == null)
		{
			mTrailRenderers = ((Component)this).GetComponentsInChildren<TrailRenderer>(true);
		}
		for (int i = 0; i < mTrailRenderers.Length; i++)
		{
			TrailRenderer val = mTrailRenderers[i];
			if ((Object)(object)val != (Object)null)
			{
				val.Clear();
			}
		}
	}
}

}
