// Migrated selected source; see current-window-container-source-manifest.json.
using Object = UnityEngine.Object;
using Zjcs.Official.World.Map13MiniMapWindows;
using Zjcs.Official.WindowOperations;
using WindowLifeType = Zjcs.Official.World.Map13MiniMapWindows.WindowLifeType;
namespace Zjcs.Official.WindowContainers
{
using Object = UnityEngine.Object;
public static class PopupWindowControlStrategyFactory
{
	public static PopupWindowControlStrategy CreateStrategy(WindowType type, WindowContainer windowContainer)
	{
		return type switch
		{
			WindowType.Panel => new PopupWindowControlStrategyPanel(windowContainer),
			WindowType.Dialog => new PopupWindowControlStrategyDialog(windowContainer),
			_ => new PopupWindowControlStrategy(windowContainer),
		};
	}
}

}
