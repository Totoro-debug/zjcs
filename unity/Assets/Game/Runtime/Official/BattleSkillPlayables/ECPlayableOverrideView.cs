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
public class ECPlayableOverrideView : BattlePlayableOverrideView, IFightGetUsePlayable
{
	[Tooltip("按该状态在宿主身上的层数选变体；0 表示不启用")]
	[SerializeField]
	private int mStatusId;

	[Tooltip("按 tag 分组的变体列表，索引 = 状态层数，越界取最后一个")]
	[SerializeField]
	private List<PlayableOverrideInfo> mOverrideInfos = new List<PlayableOverrideInfo>();

	[Tooltip("技能 / 伤害宿主适配，决定层数从谁身上读")]
	[SerializeReference]
	[SerializeField]
	private IPlayableOverrideHost mHost;

	public IFightSkillViewServices ViewServices { get; set; }
	public IFightPlayableOverrideStatusServices StatusServices { get; set; }

	private MyEntity mRoot;

	private ECViewEntityData mHostEntity;

	public override GameObject Resolve(string tag, GameObject origin)
	{
		if (mStatusId <= 0 || mHost == null || mOverrideInfos == null || mOverrideInfos.Count == 0)
		{
			return origin;
		}
		if (!mHost.SupportsTag(tag))
		{
			return origin;
		}
		ECViewEntityData hostEntity = GetHostEntity();
		if (hostEntity == null)
		{
			return origin;
		}
		MyEntity sourceEntity = mHost.GetSourceEntity(hostEntity, ViewServices);
		if (sourceEntity == null)
		{
			return origin;
		}
		int statusStack = GetStatusStack(sourceEntity);
		if (statusStack < 0)
		{
			return origin;
		}
		PlayableOverrideInfo playableOverrideInfo = FindInfo(tag);
		if (playableOverrideInfo == null || playableOverrideInfo.Playables == null || playableOverrideInfo.Playables.Count == 0)
		{
			return origin;
		}
		GameObject val = ((statusStack >= playableOverrideInfo.Playables.Count) ? playableOverrideInfo.Playables[playableOverrideInfo.Playables.Count - 1] : playableOverrideInfo.Playables[statusStack]);
		if (!((Object)(object)val != (Object)null))
		{
			return origin;
		}
		return val;
	}

	public void TryGetPlayables(ref HashSet<GameObject> playables)
	{
		if (playables == null || mOverrideInfos == null)
		{
			return;
		}
		foreach (PlayableOverrideInfo mOverrideInfo in mOverrideInfos)
		{
			if (mOverrideInfo == null || mOverrideInfo.Playables == null)
			{
				continue;
			}
			foreach (GameObject playable in mOverrideInfo.Playables)
			{
				if ((Object)(object)playable != (Object)null)
				{
					playables.Add(playable);
				}
			}
		}
	}

	private ECViewEntityData GetHostEntity()
	{
		if (mEntity != null)
		{
			return mEntity;
		}
		if (mHostEntity == null && (Object)(object)mOwner != (Object)null)
		{
			mRoot = ((Component)mOwner.transform).GetComponentInParent<MyEntity>(true);
			mHostEntity = (((Object)(object)mRoot != (Object)null) ? mRoot.Entity : null);
		}
		return mHostEntity;
	}

	private int GetStatusStack(MyEntity source)
	{
		FightHitSourceStatusAgent component = StatusServices.GetSourceStatusAgent(source);
		if (component == null || component.ApplyStatusDict == null)
		{
			return -1;
		}
		foreach (KeyValuePair<EcEntityIdentifier, FightHitSourceStatus> item in component.ApplyStatusDict)
		{
			FightHitSourceStatus value = item.Value;
			if (value != null && value.Entity.ClassId == mStatusId)
			{
				return value.StackedCount;
			}
		}
		return -1;
	}

	private PlayableOverrideInfo FindInfo(string tag)
	{
		foreach (PlayableOverrideInfo mOverrideInfo in mOverrideInfos)
		{
			if (mOverrideInfo != null && mOverrideInfo.Tag == tag)
			{
				return mOverrideInfo;
			}
		}
		return null;
	}
}

}
