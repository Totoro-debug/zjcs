// Current official managed view; see current-battle-ec-views source receipt.
using Object = UnityEngine.Object;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.StoryFollowBone;
using Zjcs.Official.World.NativeTerrain.Common;
using System.Collections.Generic;
using UnityEngine;

namespace Zjcs.Official.BattleSkillPlayables
{
[System.Serializable]
public class ECFightHitChainedView : ECFightHitView
{
	[Tooltip("上次hit为起点要播放HitPlayable, 第一次hit的起点是技能位置")]
	[SerializeField]
	private GameObject mHitToNextHitPlayable;

	private GameObject mStartGo;

	protected override void OnHitLoaded()
	{
		//IL_00d5: Unknown result type (might be due to invalid IL or missing references)
		//IL_00da: Unknown result type (might be due to invalid IL or missing references)
		//IL_00df: Unknown result type (might be due to invalid IL or missing references)
		//IL_00e5: Unknown result type (might be due to invalid IL or missing references)
		//IL_00ec: Unknown result type (might be due to invalid IL or missing references)
		//IL_00fc: Unknown result type (might be due to invalid IL or missing references)
		//IL_0101: Unknown result type (might be due to invalid IL or missing references)
		//IL_010d: Unknown result type (might be due to invalid IL or missing references)
		//IL_0062: Unknown result type (might be due to invalid IL or missing references)
		//IL_006c: Expected Obj, but got Unknown
		base.OnHitLoaded();
		if (!((Object)(object)mHitToNextHitPlayable == (Object)null) && TryGetSkillContext(out var _, out var source, out var _) && mHitComponent is FightHitChainedComponent fightHitChainedComponent)
		{
			if ((Object)(object)mStartGo == (Object)null)
			{
				mStartGo = new GameObject($"ChainedHit_{mHitComponent.Entity.ClassId}_target");
				mReleaseCancellationToken.Register(DestroyStartGo);
			}
			mStartGo.transform.SetParent(((Component)mHitEntity).transform.parent);
			IFightHitViewServices component = ViewServices;
			Vector3 pos = ViewServices.ToWorldPos(component.GridToPos(fightHitChainedComponent.StartGridPos));
			pos = FightHitViewFormula.GetPosByOffset(pos, fightHitChainedComponent.Info.Offset, ((Component)source).GetComponent<MyGridTransform>().FlipX);
			mStartGo.transform.position = pos;
			Dictionary<string, object> param = new Dictionary<string, object> {
			{
				"ChainedHitCharacterGo",
				((Component)source).gameObject
			} };
			PlayPlayable(mHitToNextHitPlayable, mStartGo, ((Component)mHitEntity).gameObject, param);
		}
	}

	private void DestroyStartGo()
	{
		if (!((Object)(object)mStartGo == (Object)null))
		{
			Object.Destroy((Object)(object)mStartGo);
			mStartGo = null;
		}
	}

	protected override Pos2d GetStartPos()
	{
		if (!(mHitComponent is FightHitChainedComponent fightHitChainedComponent))
		{
			return default;
		}
		return fightHitChainedComponent.StartGridPos;
	}

	public override void TryGetPlayables(ref HashSet<GameObject> playables)
	{
		base.TryGetPlayables(ref playables);
		if (playables != null && (Object)(object)mHitToNextHitPlayable != (Object)null)
		{
			playables.Add(mHitToNextHitPlayable);
		}
	}
}

}
