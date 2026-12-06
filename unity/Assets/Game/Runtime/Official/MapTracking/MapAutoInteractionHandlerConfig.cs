using Object = UnityEngine.Object;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Official.World.NativeTerrain.Common;
using Zjcs.Official.HomeCountControlsUI;
namespace Zjcs.Official.MapTracking
{
using Object = UnityEngine.Object;
using UnityEngine;
public class MapAutoInteractionHandlerConfig : ScriptableObject
{
	public float IntervalTime;

	public float SafeIntervalTime = 5f;

	public GameObject AutoInteractionPlayable;
}

}
