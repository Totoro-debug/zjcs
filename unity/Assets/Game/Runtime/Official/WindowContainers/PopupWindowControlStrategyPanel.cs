// Migrated selected source; see current-window-container-source-manifest.json.
using Object = UnityEngine.Object;
using Zjcs.Official.World.Map13MiniMapWindows;
using Zjcs.Official.WindowOperations;
using WindowLifeType = Zjcs.Official.World.Map13MiniMapWindows.WindowLifeType;
namespace Zjcs.Official.WindowContainers
{
using Object = UnityEngine.Object;
public class PopupWindowControlStrategyPanel : PopupWindowControlStrategy
{
	public override bool WindowCanBeParent => true;

	public PopupWindowControlStrategyPanel(WindowContainer windowContainer)
		: base(windowContainer)
	{
	}
}

}
