// Migrated selected source; see current-window-container-source-manifest.json.
using Object = UnityEngine.Object;
using Zjcs.Official.World.Map13MiniMapWindows;
using Zjcs.Official.WindowOperations;
using WindowLifeType = Zjcs.Official.World.Map13MiniMapWindows.WindowLifeType;
namespace Zjcs.Official.WindowContainers
{
using Object = UnityEngine.Object;
using System;
using System.Collections.Generic;

using System.Linq;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using System.Threading;
using Cysharp.Threading.Tasks;
using Cysharp.Threading.Tasks.CompilerServices;
using UnityEngine;
using UnityEngine.SceneManagement;


[DefaultExecutionOrder(-1)]
public class WindowContainer : MonoBehaviour, IWindowContainer
{




	[SerializeField]
	private WindowContainerType mContainerType;

	public int ContainerPriority;

	[SerializeField]
	internal List<WindowMaskBase> MaskList;

	private List<PopupWindow> mWindowList = new List<PopupWindow>();

	private int mInitialSortingOrder;

	private const int kSoringOrderInterval = 10;

	private int mCurrentSortingOrder;

	private Dictionary<WindowType, PopupWindowControlStrategy> mWindowControlStrategys = new Dictionary<WindowType, PopupWindowControlStrategy>();

	private PopupWindow mOpeningWindow;

	private IDisposable mLowMemorySubscription;

	private List<WindowMaskBase> mWindowMaskCache = new List<WindowMaskBase>();

	public WindowContainerType ContainerType => mContainerType;

	public IReadOnlyList<WindowMaskBase> ReadOnlyMaskList => MaskList;

public IWindowContainerApplication ApplicationService { get; set; }

	public IPopupWindowsFactory PopupWindowsFactory { get; set; }

public IWindowContainerManager WindowManager { get; set; }

	protected void Awake()
	{
		//IL_0036: Unknown result type (might be due to invalid IL or missing references)
		Canvas component = ((Component)this).GetComponent<Canvas>();
		mInitialSortingOrder = component.sortingOrder;
		mCurrentSortingOrder = component.sortingOrder;
		SceneManager.sceneLoaded += WindowContainer_sceneLoaded;
		mLowMemorySubscription = null;
		mLowMemorySubscription = ApplicationService.OnLowMemory.Subscribe(OnLowMemory);
	}

	protected void OnDestroy()
	{
		SceneManager.sceneLoaded -= WindowContainer_sceneLoaded;
		foreach (WindowMaskBase mask in MaskList)
		{
			mask.UnattachToWindow();
		}
		mLowMemorySubscription?.Dispose();
	}

	private void OnEnable()
	{
		DoRegister();
	}

	private void OnDisable()
	{
		DoUnregister();
	}

	protected virtual void DoRegister()
	{
		WindowManager.AddContainer(this);
		foreach (PopupWindow mWindow in mWindowList)
		{
			WindowManager.AddWindow(mWindow, mWindow.WindowNode);
		}
	}

	protected virtual void DoUnregister()
	{
		if (WindowManager == null)
		{
			return;
		}
		for (int num = mWindowList.Count - 1; num >= 0; num--)
		{
			PopupWindow popupWindow = mWindowList[num];
			if (popupWindow.AutoCloseWhenContainerDisable)
			{
				Close(((Component)popupWindow).gameObject);
			}
			else
			{
				WindowManager.RemoveWindow(popupWindow);
			}
		}
		WindowManager.RemoveContainer(this);
	}

	public async UniTask OpenWindow(PopupWindowOperation op, CancellationToken token)
    {
        PopupWindow window = await PopupWindowsFactory.Get(op.WindowPath, op.WindowName,
            (WindowLifeType)(int)op.LifeType, this, token);
        op.GameObject = window.gameObject;
        mOpeningWindow = window;
        bool shouldClose = TryGetDuplicateWindow(window, out PopupWindow duplicate, out bool isTop);
        bool reopenWindowInTop = shouldClose & isTop;
        WindowMaskBase mask = GetMask(MaskList, window);
        try
        {
            if (mask != null) await mask.Prepare(window, reopenWindowInTop, token);
            if (shouldClose) await InternalClose(duplicate, duplicate.IsPause);
            window.OnShowing += new Action<PopupWindow>(OnWindowShowing);
            InternalOpen(op);
        }
        finally { mOpeningWindow = null; }
    }

	private void InternalOpen(PopupWindowOperation operation)
	{
		//IL_0030: Unknown result type (might be due to invalid IL or missing references)
		//IL_0035: Unknown result type (might be due to invalid IL or missing references)
		//IL_00be: Unknown result type (might be due to invalid IL or missing references)
		PopupWindow popupWindow = operation.GameObject.GetComponent<PopupWindow>();
		try
		{
			operation.InitMethod?.Invoke(operation.GameObject);
		}
		catch (Exception ex)
        {
            Debug.LogError("Init Window Exception, windowPath:" + operation.WindowPath + "\n" + ex);
        }
		GetControlStrategy(popupWindow.WindowType).OnWindowOpen(popupWindow);
		mWindowList.Add(popupWindow);
		WindowManager.AddWindow(popupWindow, operation.WindowNode);
		((Component)popupWindow).transform.SetAsLastSibling();
		popupWindow.Resume();
		UniTaskExtensions.Forget(popupWindow.Show(operation.Instant));
	}

	public void Close(GameObject go, bool instant = false)
	{
		//IL_0013: Unknown result type (might be due to invalid IL or missing references)
		PopupWindow component = go.GetComponent<PopupWindow>();
		if ((Object)(object)component != (Object)null)
		{
			UniTaskExtensions.Forget(InternalClose(component, instant));
			mCurrentSortingOrder = ((mWindowList.Count > 0) ? mWindowList[mWindowList.Count - 1].Canvas.sortingOrder : mInitialSortingOrder);
		}
		else
		{
			RemoveNullWindow();
		}
		UpdateMask();
		PopupWindowsFactory.TryDestroyLeastUsedCachedWindow(HasWindow);
	}

	private async UniTask InternalClose(PopupWindow window, bool instant = false)
    {
        mWindowList.Remove(window);
        WindowManager.RemoveWindow(window);
        PopupWindow parent = window.WindowDependence.Parent;
        if (parent != null) parent.WindowDependence.RemoveChild(window);
        window.WindowDependence.SetParent(null);
        for (int index = window.WindowDependence.Children.Count - 1; index >= 0; index--)
            InternalClose(window.WindowDependence.Children[index], instant).Forget();
        await window.Hide(instant);
        PopupWindowsFactory.Return(window);
    }

	private void RemoveNullWindow()
	{
		for (int num = mWindowList.Count - 1; num >= 0; num--)
		{
			if ((Object)(object)mWindowList[num] == (Object)null)
			{
				mWindowList.RemoveAt(num);
			}
		}
	}

	private void UpdateMask()
	{
		mWindowMaskCache.Clear();
		mWindowMaskCache.AddRange(MaskList);
		for (int num = mWindowList.Count - 1; num >= 0; num--)
		{
			PopupWindow popupWindow = mWindowList[num];
			WindowMaskBase mask = GetMask(mWindowMaskCache, popupWindow);
			if ((Object)(object)mask != (Object)null)
			{
				mWindowMaskCache.Remove(mask);
				if ((Object)(object)mask.AttachWindow != (Object)(object)popupWindow)
				{
					mask.AttachToWindow(popupWindow);
				}
				else
				{
					mask.Refresh();
				}
			}
		}
		foreach (WindowMaskBase item in mWindowMaskCache)
		{
			item.UnattachToWindow();
		}
	}

	public void UpdateMaskByWindow(PopupWindow window)
	{
		foreach (WindowMaskBase mask in MaskList)
		{
			if (!((Object)(object)mask.AttachWindow != (Object)(object)window))
			{
				mask.Refresh();
				break;
			}
		}
	}

	private WindowMaskBase GetMask(List<WindowMaskBase> list, PopupWindow window)
	{
		if (window.FullScreen)
		{
			return null;
		}
		foreach (WindowMaskBase item in list)
		{
			if (item.MaskType == window.MaskType)
			{
				return item;
			}
		}
		return null;
	}

	internal void SetWindowParent(PopupWindow window)
	{
		for (int num = mWindowList.Count - 1; num >= 0; num--)
		{
			PopupWindow popupWindow = mWindowList[num];
			if (!((Object)(object)popupWindow == (Object)(object)window) && GetControlStrategy(popupWindow.WindowType).WindowCanBeParent)
			{
				window.WindowDependence.SetParent(popupWindow);
				popupWindow.WindowDependence.AddChild(window);
				break;
			}
		}
	}

	internal PopupWindowControlStrategy GetControlStrategy(WindowType type)
	{
		if (!mWindowControlStrategys.TryGetValue(type, out var value))
		{
			value = PopupWindowControlStrategyFactory.CreateStrategy(type, this);
			mWindowControlStrategys.Add(type, value);
		}
		return value;
	}

	public bool TryCloseLast(bool instant = false)
	{
		if (mWindowList.Count > 0)
		{
			PopupWindow popupWindow = mWindowList[mWindowList.Count - 1];
			Close(((Component)popupWindow).gameObject, instant);
			return true;
		}
		return false;
	}

	public int CloseAll(bool instant = false, Predicate<PopupWindow> predicate = null)
	{
		int num = 0;
		for (int num2 = mWindowList.Count - 1; num2 >= 0; num2--)
		{
			PopupWindow popupWindow = mWindowList[num2];
			if (!((Object)(object)popupWindow == (Object)null) && (predicate == null || predicate(popupWindow)))
			{
				Close(((Component)popupWindow).gameObject, instant);
				num++;
			}
		}
		return num;
	}

	public bool HasWindowPopup()
	{
		return mWindowList.Count > 0;
	}

	public bool HasWindowType(WindowType windowType)
	{
		foreach (PopupWindow mWindow in mWindowList)
		{
			if (mWindow.WindowType == windowType)
			{
				return true;
			}
		}
		return false;
	}

	public PopupWindow GetTopWindow()
	{
		return mWindowList.LastOrDefault();
	}

	public WindowType GetLastWindowTypeWithIgnore(HashSet<WindowType> ignore)
	{
		PopupWindow lastWindowWithIgnore = GetLastWindowWithIgnore(ignore);
		if ((Object)(object)lastWindowWithIgnore != (Object)null)
		{
			return lastWindowWithIgnore.WindowType;
		}
		return WindowType.None;
	}

	public PopupWindow GetLastWindowWithIgnore(HashSet<WindowType> ignore)
	{
		if (mWindowList.Count == 0)
		{
			return null;
		}
		for (int num = mWindowList.Count - 1; num >= 0; num--)
		{
			PopupWindow popupWindow = mWindowList[num];
			if (!ignore.Contains(popupWindow.WindowType))
			{
				return popupWindow;
			}
		}
		return null;
	}

	public bool TryCloseWindowByType(List<WindowType> types, bool instant = false)
	{
		bool result = false;
		for (int num = mWindowList.Count - 1; num >= 0; num--)
		{
			PopupWindow popupWindow = mWindowList[num];
			if (types.Contains(popupWindow.WindowType))
			{
				result = true;
				Close(((Component)popupWindow).gameObject, instant);
			}
		}
		return result;
	}

	public PopupWindow GetWindow(string windowName)
	{
		return mWindowList.Find((PopupWindow pop) => ((Object)((Component)pop).gameObject).name == windowName);
	}

	public bool HasWindow(PopupWindow window)
	{
		if (!mWindowList.Contains(window))
		{
			return (Object)(object)mOpeningWindow == (Object)(object)window;
		}
		return true;
	}

	private bool TryGetDuplicateWindow(PopupWindow window, out PopupWindow duplicateWindow, out bool isTop)
	{
		isTop = false;
		duplicateWindow = null;
		PopupWindow topWindow = GetTopWindow();
		if ((Object)(object)topWindow != (Object)null && topWindow.WindowName == window.WindowName)
		{
			isTop = true;
			duplicateWindow = topWindow;
			return true;
		}
		if (!window.IsDuplicate && GetWindow(window.WindowName) != null)
		{
			duplicateWindow = window;
			return true;
		}
		return false;
	}

	private void WindowContainer_sceneLoaded(Scene scene, LoadSceneMode loadMode)
	{
		PopupWindowsFactory.DestroyWindows((PopupWindow window) => window.WindowLifeType == WindowLifeType.PassiveGlobal && !HasWindow(window));
	}

	private void OnLowMemory()
	{
		PopupWindowsFactory.DestroyWindows((PopupWindow window) => !HasWindow(window));
	}

	private void OnWindowShowing(PopupWindow window)
	{
		window.OnShowing -= new Action<PopupWindow>(OnWindowShowing);
		int num = mCurrentSortingOrder + 10;
		mCurrentSortingOrder = num;
		window.SetCanvasSortingOrder(mCurrentSortingOrder);
		UpdateMask();
	}
}

}
