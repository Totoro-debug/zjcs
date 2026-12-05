// Migrated selected source; see current-shared-popup-source-manifest.json.
using Object = UnityEngine.Object;
namespace Zjcs.Official.World.Map13MiniMapWindows
{
using UnityEngine;

public sealed class PopupWindowFullScreenOverride : MonoBehaviour
{
	[SerializeField]
	private bool mFullScreen = true;

	private PopupWindow mPopupWindow;

	public bool FullScreen => mFullScreen;

	private void OnEnable()
	{
		if ((Object)(object)mPopupWindow == (Object)null)
		{
			mPopupWindow = FindOwnerWindow();
		}
		if ((Object)(object)mPopupWindow == (Object)null)
		{
			Debug.LogError("PopupWindowFullScreenOverride.OnEnable 找不到父节点上的 PopupWindow, go:" + gameObject.name);
		}
		else
		{
			mPopupWindow.AddFullScreenOverride(this);
		}
	}

	private void OnDisable()
	{
		if (!((Object)(object)mPopupWindow == (Object)null))
		{
			mPopupWindow.RemoveFullScreenOverride(this);
		}
	}

	private PopupWindow FindOwnerWindow()
	{
		PopupWindow[] componentsInParent = ((Component)this).GetComponentsInParent<PopupWindow>(true);
		if (componentsInParent.Length == 0)
		{
			return null;
		}
		return componentsInParent[componentsInParent.Length - 1];
	}
}

}
