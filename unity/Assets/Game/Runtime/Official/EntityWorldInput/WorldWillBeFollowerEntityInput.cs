// Current original client body; see current-island-chick-views source receipt.
using Object = UnityEngine.Object;
using Zjcs.Official.LegacyWorldStages;

namespace Zjcs.Official.EntityWorldInput
{
    public interface IWorldWillBeFollowerInputContext : IWorldInputPlayerContext
    {
        IWorldInputMapCharacter MyMapCharacter { get; }
        int CheckPlayerInteraction(LegacyWorldStageComponentData stage, IWorldInputCharacter character);
    }

public class WorldWillBeFollowerEntityInput : WorldStageInput
{
	public new IWorldWillBeFollowerInputContext MapMyCharacterManager { get; set; }

	public override WorldEntityInputPriority Priority => WorldEntityInputPriority.High;

	public override bool ClickByGridCheck()
	{
		if (!base.ClickByGridCheck())
		{
			return false;
		}
		IWorldInputMapCharacter mapCharacter = MapMyCharacterManager.MyMapCharacter;
		if (mapCharacter != null && mapCharacter.Character?.IsLeader == false)
		{
			return false;
		}
		return MapMyCharacterManager.CheckPlayerInteraction(mWorldStageComponent, mapCharacter.Character) == 0;
	}
}

}
