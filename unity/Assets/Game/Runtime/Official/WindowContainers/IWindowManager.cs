// Migrated selected source; see current-window-container-source-manifest.json.
using Object = UnityEngine.Object;
using Zjcs.Official.World.Map13MiniMapWindows;
using Zjcs.Official.WindowOperations;
using WindowLifeType = Zjcs.Official.WindowOperations.WindowLifeType;
namespace Zjcs.Official.WindowContainers
{
using Object = UnityEngine.Object;
using Zjcs.Official.StoryPlayables;
using System;
using System.Collections.Generic;
using UnityEngine;

public interface IWindowManager
{
	GAction<GameObject> OnWindowsOpening { get; set; }

	GAction<GameObject> OnWindowOpened { get; set; }

	GAction<GameObject> OnWindowClosing { get; set; }

	GAction<GameObject> OnWindowClosed { get; set; }

	GAction<GameObject> OnWindowRemoved { get; set; }

	GAction<GameObject> OnWindowFullScreenDisplayChanged { get; set; }

	GAction<bool> OnOpeningWindowStateChanged { get; set; }

	IEnumerable<PopupWindow> Windows { get; }

	PopupWindow GetWindow(string windowName);

	PopupWindowOperation Popup(IWindowOperator windowOperator, PopupWindowOperation operation);

	void Close(GameObject window, bool instant);

	void Close(string windowName, bool instant);

	int CloseAll(bool instant = false, Predicate<PopupWindow> predicate = null);
}

}
