// Current official managed view; see current-battle-ec-views source receipt.
using Object = UnityEngine.Object;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.StoryFollowBone;
using Zjcs.Official.World.NativeTerrain.Common;

namespace Zjcs.Official.BattleSkillPlayables
{
public interface IPlayableOverrideHost
{
	bool SupportsTag(string tag);

	MyEntity GetSourceEntity(ECViewEntityData host, IFightSkillViewServices services);
}

}
