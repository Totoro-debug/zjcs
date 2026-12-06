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
using UnityEngine;

public interface IDirectionGuiderWayProvider
{
	int InstanceId { get; }

	Camera Camera { get; }

	Canvas Canvas { get; }

	Transform UISlot { get; }

	Transform MapSlot { get; }

	(float width, float height) GetSafeAreaWidthAndHeight();
}

}
