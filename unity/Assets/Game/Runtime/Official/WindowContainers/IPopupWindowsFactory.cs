// Migrated selected source; see current-window-container-source-manifest.json.
using Object = UnityEngine.Object;
using Zjcs.Official.World.Map13MiniMapWindows;
using Zjcs.Official.WindowOperations;
using WindowLifeType = Zjcs.Official.World.Map13MiniMapWindows.WindowLifeType;
namespace Zjcs.Official.WindowContainers
{
using Object = UnityEngine.Object;
using System;
using System.Threading;
using Cysharp.Threading.Tasks;



public interface IPopupWindowsFactory
{
	UniTask<PopupWindow> Get(string windowPath, string windowName, WindowLifeType lifeType, IWindowContainer container, CancellationToken cancellationToken);

	void Return(PopupWindow window);

	void TryDestroyLeastUsedCachedWindow(Func<PopupWindow, bool> excludePredicate);

	void DestroyWindows(Predicate<PopupWindow> predicate = null);
}

}
