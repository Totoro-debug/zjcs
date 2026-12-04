// Complete selected official source; platform state and services are explicit.
using Object = UnityEngine.Object;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.StorySourceFade;
using Zjcs.Official.StoryAnimation;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.CombatAppearance;
using Zjcs.Official.MapRootViews;
using MapRegionStatus = Zjcs.Official.MapRootViews.MapRegionStatus;
using Zjcs.Official.World.NativeTerrain.Common;
using MyContainer = Zjcs.Official.EntityContainers.MyContainer;

namespace Zjcs.Official.MapCharacterViews
{
public enum DirectionGuiderItemType
{
	Player = 0,
	MapItem = 1,
	MapMonster = 2,
	MapPosList = 3,
	EntityRedDot = 5,
	EntityInteraction = 6,
	VoidFissure = 7,
	HighValueMonster = 8,
	ActivityItem = 9,
	Photo = 10,
	DemonInvade = 11,
	PersonalPhoto = 12
}
}
