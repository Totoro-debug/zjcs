// Migrated selected source; see current-window-container-source-manifest.json.
using Object = UnityEngine.Object;
using Zjcs.Official.World.Map13MiniMapWindows;
using Zjcs.Official.WindowOperations;
using WindowLifeType = Zjcs.Official.World.Map13MiniMapWindows.WindowLifeType;
namespace Zjcs.Official.WindowContainers
{
using Object = UnityEngine.Object;


public class CachedWindow
{
	public PopupWindow Window { get; private set; }

	public int LastUseTime { get; private set; }

	public CachedWindow(PopupWindow window, int useTime)
	{
		Window = window;
		LastUseTime = useTime;
	}

	public void UpdateUseTime(int useTime)
	{
		LastUseTime = useTime;
	}
}

}
