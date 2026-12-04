// Complete selected original client source; see current map-character-effects receipt.
using Object = UnityEngine.Object;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.EntityMapViews;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.StoryPlayableManager;
using Zjcs.Official.CombatAppearance;
using Zjcs.Official.World.NativeTerrain.Common;
using IMyEntityStartPostEventReceiver = Zjcs.Official.EntityLifecycle.IMyEntityStartPostEventReceiver;
using IMyEntityRemovePreEventReceiver = Zjcs.Official.EntityLifecycle.IMyEntityRemovePreEventReceiver;
using System;
using UnityEngine;

namespace Zjcs.Official.MapCharacterEffects
{
[Serializable]
public class MoveEffectProviderForMoveType : IMoveEffectProvider
{
	[SerializeField]
	private MyMapCharacterStatusType mStatusType;

	[SerializeField]
	private MonoDictionary<MapMoveType, GameObject> mMoveTypeEffectDict;

	public MyMapCharacterStatusType StatusType => mStatusType;

	public GameObject GetEffect(MapMoveType moveType)
	{
		mMoveTypeEffectDict.TryGetValue(moveType, out var value);
		return value;
	}
}
}
