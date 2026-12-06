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
using System.Collections.Generic;
using UnityEngine;

public interface IDirectionGuiderItemProvider
{
	DirectionGuiderItemType ItemType { get; }

	DirectionGuiderItemPriority Priority { get; }

	Vector3 GetPosition();

	ADirectionGuiderItemUIBase Borrow();

	void Return();

	IDirectionGuiderItemProvider GetNextShow(List<IDirectionGuiderItemProvider> providers);
}

}
