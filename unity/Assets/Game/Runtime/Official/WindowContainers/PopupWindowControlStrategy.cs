// Migrated selected source; see current-window-container-source-manifest.json.
using Object = UnityEngine.Object;
using Zjcs.Official.World.Map13MiniMapWindows;
using Zjcs.Official.WindowOperations;
using WindowLifeType = Zjcs.Official.World.Map13MiniMapWindows.WindowLifeType;
namespace Zjcs.Official.WindowContainers
{
using Object = UnityEngine.Object;
public class PopupWindowControlStrategy
{
	protected WindowContainer mContainer;

	public virtual bool WindowCanBeParent { get; }

	public PopupWindowControlStrategy(WindowContainer windowContainer)
	{
		mContainer = windowContainer;
	}

	public virtual void OnWindowOpen(PopupWindow window)
	{
	}
}

}
