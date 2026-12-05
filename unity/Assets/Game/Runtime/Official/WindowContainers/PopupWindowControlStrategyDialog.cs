// Migrated selected source; see current-window-container-source-manifest.json.
using Object = UnityEngine.Object;
using Zjcs.Official.World.Map13MiniMapWindows;
using Zjcs.Official.WindowOperations;
using WindowLifeType = Zjcs.Official.World.Map13MiniMapWindows.WindowLifeType;
namespace Zjcs.Official.WindowContainers
{
using Object = UnityEngine.Object;
public class PopupWindowControlStrategyDialog : PopupWindowControlStrategy
{
	public override bool WindowCanBeParent => false;

	public PopupWindowControlStrategyDialog(WindowContainer windowContainer)
		: base(windowContainer)
	{
	}

	public override void OnWindowOpen(PopupWindow window)
	{
		mContainer.SetWindowParent(window);
	}
}

}
