using Object = UnityEngine.Object;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeLabelUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using Zjcs.Official.World.NativeTerrain.Common;
using EcEntityIdentifier = Zjcs.Official.StoryPlayables.EcEntityIdentifier;
namespace Zjcs.Official.MapTracking
{
using Object = UnityEngine.Object;

public class MapEntityGuiderMonsterData : MapEntityGuiderData
{
	public int MonsterId;

	public override MapEntityGuiderType GuiderType => MapEntityGuiderType.Monster;

	public override string Icon => Facts.MonsterIcon(MonsterId);
}

}
