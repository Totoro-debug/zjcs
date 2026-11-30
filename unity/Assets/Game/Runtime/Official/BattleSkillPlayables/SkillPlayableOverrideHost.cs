// Current official managed view; see current-battle-ec-views source receipt.
using Object = UnityEngine.Object;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.StoryFollowBone;
using Zjcs.Official.World.NativeTerrain.Common;
using System;

namespace Zjcs.Official.BattleSkillPlayables
{
[Serializable]
public sealed class SkillPlayableOverrideHost : IPlayableOverrideHost
{
	private static readonly string[] kTags = new string[5] { "myPlayablePrefab", "UpPlayablePrefab", "DownPlayablePrefab", "LeftPlayablePrefab", "RightPlayablePrefab" };

	public bool SupportsTag(string tag)
	{
		return Array.IndexOf(kTags, tag) >= 0;
	}

	public MyEntity GetSourceEntity(ECViewEntityData host, IFightSkillViewServices services)
	{
		FightSkillComponent component = host.GetComponent<FightSkillComponent>();
		if (component == null)
		{
			return null;
		}
		return services.GetEntity(component.SrcEntityId);
	}
}

}
