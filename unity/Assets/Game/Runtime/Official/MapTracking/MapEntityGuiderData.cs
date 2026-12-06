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

public abstract class MapEntityGuiderData
{
	public ITrackingFacts Facts { get; set; }
	public int MapClassId;

	public List<int> AreaList;

	public int Index;

	public abstract MapEntityGuiderType GuiderType { get; }

	public abstract string Icon { get; }
}

}
