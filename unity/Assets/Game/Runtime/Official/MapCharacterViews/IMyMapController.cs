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
using UnityEngine;

namespace Zjcs.Official.MapCharacterViews
{
public interface IMyMapController
{
	Vector3 WorldPos { get; }

	MoveAgent MoveAgent { get; }

	GameObject GameObject { get; }

	IMapCharacter MapCharacter { get; }

	Pos2d GridPos { get; }

	MyEntity MyEntity { get; }

	GridMoverComponentData GridMover { get; }

	ActionAgentComponentData ActionAgentComponent { get; }

	MyGridTransform MyGridTransform { get; }

	MyMapRegionStatus MyMapRegionStatus { get; }

	IMapCharacterIcon MyIcon { get; }

	MyMapCharacterStatusType GetStatusType();

	void TeamMemberPlayerStatusUpdate();

	void SetModelShowOrder(int order);

	void StartOnlyClientMove(MyMapCharacterStatusType type);

	void EndOnlyClientMove();
}
}
