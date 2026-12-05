// Migrated selected source; see current-window-queue-source-manifest.json.

namespace Zjcs.Official.WindowOperations
{
using Object = UnityEngine.Object;
public class WindowQueuePriorityProvider : IWindowQueuePriorityProvider
{
		public WindowQueuePrioritySettings Settings { private get; set; }

	public WindowPrioritySetting GetPrioritySetting(string windowName)
	{
		Settings.TryGetWindowPrioritySetting(windowName, out var prioritySetting);
		return prioritySetting;
	}
}

}
