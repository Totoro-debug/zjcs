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

using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using System.Threading;
using Cysharp.Threading.Tasks;
using Cysharp.Threading.Tasks.CompilerServices;
using UnityEngine;
[DefaultExecutionOrder(-1)]
public class WindowManager : IWindowManager, IWindowContainerManager, IMap13PopupWindowHost, IDisposable
{
	private class PopupWindowBehaviour
	{
		public PopupWindowOperation PopupWindowOperation { get; private set; }

		public int ContainerId { get; private set; }

		public CancellationTokenSource CancellationTokenSource { get; private set; }

		public PopupWindowBehaviour(PopupWindowOperation popupWindowOperation, WindowContainer container)
		{
			PopupWindowOperation = popupWindowOperation;
			ContainerId = ((object)container).GetHashCode();
			CancellationTokenSource = new CancellationTokenSource();
		}

		public void Stop()
		{
			if (CancellationTokenSource != null)
			{
				CancellationTokenSource.Cancel();
				CancellationTokenSource.Dispose();
				CancellationTokenSource = null;
			}
		}

		public void Done(PopupWindowOperationResult result)
		{
			PopupWindowOperation.Done(result);
			CancellationTokenSource?.Dispose();
			CancellationTokenSource = null;
		}

		public bool IsPopupByTargetContainer(WindowContainer container)
		{
			return ((object)container).GetHashCode() == ContainerId;
		}

		public bool IsPopupTargetWindow(string windowName)
		{
			return PopupWindowOperation.WindowName == windowName;
		}
	}



	private class WindowContainerComparer : IComparer<WindowContainer>
	{
		public int Compare(WindowContainer x, WindowContainer y)
		{
			if (x.ContainerPriority != y.ContainerPriority)
			{
				return x.ContainerPriority - y.ContainerPriority;
			}
			return ((object)x).GetHashCode() - ((object)y).GetHashCode();
		}
	}



	private WindowPopupQueue mWaitForPopupData = new WindowPopupQueue();

	private PopupWindowBehaviour mCurPopupWindowBehaviour;

	internal List<PopupWindow> WindowList = new List<PopupWindow>();

	internal Dictionary<string, List<PopupWindow>> WindowNodeDict = new Dictionary<string, List<PopupWindow>>();

	private readonly SortedSet<WindowContainer> mWindowContainers = new SortedSet<WindowContainer>(new WindowContainerComparer());



	private readonly List<IDisposable> mSubscriptions = new List<IDisposable>();
	private bool mDisposed;

	public GAction<GameObject> OnWindowsOpening { get; set; } = new GAction<GameObject>();

	public GAction<GameObject> OnWindowOpened { get; set; } = new GAction<GameObject>();

	public GAction<GameObject> OnWindowClosing { get; set; } = new GAction<GameObject>();

	public GAction<GameObject> OnWindowClosed { get; set; } = new GAction<GameObject>();

	public GAction<GameObject> OnWindowRemoved { get; set; } = new GAction<GameObject>();

	public GAction<GameObject> OnWindowFullScreenDisplayChanged { get; set; } = new GAction<GameObject>();

	public GAction<bool> OnOpeningWindowStateChanged { get; set; } = new GAction<bool>();

	public IWindowQueuePriorityProvider WindowQueuePriorityProvider { get; set; }

	public bool IsPopingUp
	{
		get
		{
			if (mWaitForPopupData.OpList.Count <= 0)
			{
				return OpeningWindow;
			}
			return true;
		}
	}

	public bool HasQueueOp => mWaitForPopupData.QueueOps.Count > 0;

	public static WindowManager Instance { get; private set; }

	public bool OpeningWindow => mCurPopupWindowBehaviour != null;

	public IEnumerable<PopupWindow> Windows => WindowList;

	public WindowManager()
    {
        if (Instance != null) throw new Exception("WindowManager is a singleton, cannot create multiple instances.");
        Instance = this;
        mSubscriptions.Add(OnWindowOpened.Subscribe(PopupWindow_OnOpenedEvent));
        mSubscriptions.Add(OnWindowClosing.Subscribe(PopupWindow_OnHidingEvent));
        mSubscriptions.Add(OnWindowClosed.Subscribe(PopupWindow_OnHideEvent));
        mSubscriptions.Add(OnWindowFullScreenDisplayChanged.Subscribe(PopupWindow_OnFullScreenDisplayChangedEvent));
        ExecuteWindow().Forget();
    }

	public void Dispose()
    {
        // The official manager lives until application shutdown. An owned
        // offline scope also ends its execution loop when it is disposed.
        mDisposed = true;
        if (OpeningWindow) mCurPopupWindowBehaviour.Stop();
        foreach (IDisposable subscription in mSubscriptions) subscription.Dispose();
        mSubscriptions.Clear();
        Instance = null;
    }

	private async UniTaskVoid ExecuteWindow()
    {
        while (!mDisposed)
        {
            PopupWindowOperation op = mWaitForPopupData.Pop();
            WindowContainer container = op == null ? null : GetContainer(op.LifeType);
            if (op == null || container == null)
            {
                op?.Done(PopupWindowOperationResult.Cacnel);
                await UniTask.NextFrame();
                continue;
            }
            mCurPopupWindowBehaviour = new PopupWindowBehaviour(op, container);
            OnOpeningWindowStateChanged.SafeInvoke(true);
            PopupWindowOperationResult result;
            try
            {
                await container.OpenWindow(mCurPopupWindowBehaviour.PopupWindowOperation,
                    mCurPopupWindowBehaviour.CancellationTokenSource.Token);
                result = PopupWindowOperationResult.Success;
                mWaitForPopupData.TrySetCurrentQueueOp(op);
            }
            catch (Exception ex)
            {
                if (ex is OperationCanceledException) result = PopupWindowOperationResult.Cacnel;
                else
                {
                    Debug.LogError("OpenWindow Exception, path:" + mCurPopupWindowBehaviour.PopupWindowOperation.WindowPath + "\n" + ex);
                    result = PopupWindowOperationResult.Fail;
                }
            }
            mCurPopupWindowBehaviour.Done(result);
            mCurPopupWindowBehaviour = null;
            OnOpeningWindowStateChanged.SafeInvoke(false);
        }
    }

	public bool AddContainer(WindowContainer container)
	{
		return mWindowContainers.Add(container);
	}

	public bool RemoveContainer(WindowContainer container)
	{
		TryStopPopupWindowOperationOfContainer(container);
		return mWindowContainers.Remove(container);
	}

	public WindowContainer GetContainer(WindowLifeType type)
	{
		WindowContainerType windowContainerType = GetTargetContainerType(type);
		foreach (WindowContainer mWindowContainer in mWindowContainers)
		{
			if (mWindowContainer.ContainerType == windowContainerType)
			{
				return mWindowContainer;
			}
		}
		return null;
		static WindowContainerType GetTargetContainerType(WindowLifeType windowLifeType)
		{
			if (windowLifeType != WindowLifeType.Local && (uint)(windowLifeType - 1) <= 1u)
			{
				return WindowContainerType.Global;
			}
			return WindowContainerType.Local;
		}
	}

	public WindowContainer GetContainerByWindow(PopupWindow window)
	{
		foreach (WindowContainer mWindowContainer in mWindowContainers)
		{
			if (mWindowContainer.HasWindow(window))
			{
				return mWindowContainer;
			}
		}
		return null;
	}

	internal void PopupWindow_OnOpenedEvent(GameObject gameObject)
	{
		PopupWindow component = gameObject.GetComponent<PopupWindow>();
		if (component.FullScreenDisplay)
		{
			PauseWindowsBefore(component);
		}
	}

	internal void PopupWindow_OnHidingEvent(GameObject gameObject)
	{
		PopupWindow component = gameObject.GetComponent<PopupWindow>();
		if (component.FullScreenDisplay)
		{
			ResumeWindowsBefore(component);
		}
	}

	internal void PopupWindow_OnFullScreenDisplayChangedEvent(GameObject gameObject)
	{
		PopupWindow component = gameObject.GetComponent<PopupWindow>();
		if (component.State == PopupWindow.EState.Show && WindowList.Contains(component))
		{
			if (component.FullScreenDisplay)
			{
				PauseWindowsBefore(component);
			}
			else
			{
				ResumeWindowsBefore(component);
			}
		}
	}

	internal void PopupWindow_OnHideEvent(GameObject gameObject)
	{
		mWaitForPopupData.OnWindowClosed(gameObject);
	}

	public void AddWindow(PopupWindow window, string node)
	{
		AddWindowToList(window);
		AddWindowToNode(node, window);
	}

	public void RemoveWindow(PopupWindow window)
	{
		bool flag = RemoveWindowFromList(window);
		RemoveWindowFromNode(window);
		if (flag)
		{
			OnWindowRemoved.SafeInvoke(((Component)window).gameObject);
		}
	}

	private void AddWindowToList(PopupWindow window)
	{
		if ((WindowLifeType)(int)window.WindowLifeType != WindowLifeType.Local)
		{
			WindowList.Add(window);
			return;
		}
		for (int i = 0; i < WindowList.Count; i++)
		{
			if ((WindowLifeType)(int)WindowList[i].WindowLifeType != WindowLifeType.Local)
			{
				WindowList.Insert(i, window);
				return;
			}
		}
		WindowList.Add(window);
	}

	private bool RemoveWindowFromList(PopupWindow window)
	{
		return WindowList.Remove(window);
	}

	private void AddWindowToNode(string node, PopupWindow window)
	{
		if (!string.IsNullOrEmpty(node))
		{
			if (!WindowNodeDict.TryGetValue(node, out var value))
			{
				value = new List<PopupWindow>();
				WindowNodeDict.Add(node, value);
			}
			window.WindowNode = node;
			value.Add(window);
		}
	}

	private void RemoveWindowFromNode(PopupWindow window)
	{
		string windowNode = window.WindowNode;
		if (!string.IsNullOrEmpty(windowNode) && WindowNodeDict.TryGetValue(windowNode, out var value))
		{
			window.WindowNode = string.Empty;
			value.Remove(window);
			if (value.Count == 0)
			{
				WindowNodeDict.Remove(windowNode);
			}
		}
	}

	private void TryStopPopupWindowOperationOfContainer(WindowContainer windowContainer)
    {
        if (OpeningWindow && mCurPopupWindowBehaviour.IsPopupByTargetContainer(windowContainer))
        {
            mCurPopupWindowBehaviour.Stop();
            Debug.Log("CancelPopupWindowOperationOfContainer, containerType: " + windowContainer.ContainerType);
        }
    }

	private void TryStopPopupWindowOperationOfWindow(string windowName)
    {
        if (OpeningWindow && mCurPopupWindowBehaviour.IsPopupTargetWindow(windowName))
        {
            mCurPopupWindowBehaviour.Stop();
            Debug.Log("TryStopPopupWindowOperationOfWindow, windowName: " + windowName);
        }
    }

	private void TryStopPopupWindowOperation()
    {
        if (OpeningWindow)
        {
            mCurPopupWindowBehaviour.Stop();
            Debug.Log("TryStopPopupWindowOperationOfWindow");
        }
    }

	private void PauseWindowsBefore(PopupWindow currentWindow)
	{
		int num = WindowList.IndexOf(currentWindow) - 1;
		while (num >= 0)
		{
			PopupWindow popupWindow = WindowList[num];
			if (!popupWindow.IsPause)
			{
				popupWindow.Pause();
				GetContainerByWindow(popupWindow).UpdateMaskByWindow(popupWindow);
			}
			if (!popupWindow.FullScreenDisplay || popupWindow.State != PopupWindow.EState.Show)
			{
				num--;
				continue;
			}
			break;
		}
	}

	private void ResumeWindowsBefore(PopupWindow currentWindow)
	{
		int num = WindowList.Count - 1;
		while (num >= 0)
		{
			PopupWindow popupWindow = WindowList[num];
			if (popupWindow.IsPause)
			{
				popupWindow.Resume();
				GetContainerByWindow(popupWindow).UpdateMaskByWindow(popupWindow);
			}
			if (!popupWindow.FullScreenDisplay || popupWindow.State != PopupWindow.EState.Show)
			{
				num--;
				continue;
			}
			break;
		}
	}

	private PopupWindow GetContextWindow(IWindowOperator windowOperator, PopupWindowOperation operation)
	{
		PopupWindow result = null;
		if (windowOperator != null && (Object)(object)windowOperator.Operator != (Object)null)
		{
			result = windowOperator.Operator.GetComponentInParent<PopupWindow>();
		}
		else if (operation.AutoAdjustByWindowContext)
		{
			result = GetTopWindow();
		}
		return result;
	}

	public PopupWindowOperation Popup(IWindowOperator windowOperator, PopupWindowOperation operation)
	{
		PopupWindow contextWindow = GetContextWindow(windowOperator, operation);
		if ((Object)(object)contextWindow != (Object)null)
		{
			if (operation.LifeType == WindowLifeType.Local && (Object)(object)contextWindow != (Object)null)
			{
				WindowLifeType windowLifeType = (WindowLifeType)(int)contextWindow.WindowLifeType;
				if (windowLifeType != WindowLifeType.Local && (uint)(windowLifeType - 1) <= 1u)
				{
					operation.LifeType = WindowLifeType.PassiveGlobal;
				}
			}
			if (string.IsNullOrEmpty(operation.WindowNode) && (Object)(object)contextWindow != (Object)null)
			{
				operation.WindowNode = contextWindow.WindowNode;
			}
		}
		mWaitForPopupData.Push(operation);
		return operation;
	}

	public bool CloseLast(bool instant = false)
	{
		foreach (WindowContainer mWindowContainer in mWindowContainers)
		{
			if (mWindowContainer.TryCloseLast(instant))
			{
				return true;
			}
		}
		return false;
	}

	public int CloseAll(bool instant = false, Predicate<PopupWindow> predicate = null)
	{
		int num = 0;
		foreach (WindowContainer mWindowContainer in mWindowContainers)
		{
			num += mWindowContainer.CloseAll(instant, predicate);
		}
		ClearWaitForPopupData();
		TryStopPopupWindowOperation();
		return num;
	}

	public void ClearWaitForPopupData()
	{
		mWaitForPopupData.Clear();
	}

	public void Close(string windowName, bool instant = false)
	{
		mWaitForPopupData.Remove(windowName);
		TryStopPopupWindowOperationOfWindow(windowName);
		PopupWindow window = GetWindow(windowName);
		while ((Object)(object)window != (Object)null)
		{
			Close(((Component)window).gameObject, instant);
			window = GetWindow(windowName);
		}
	}

	public void Close(GameObject go, bool instant = false)
	{
		//IL_001e: Unknown result type (might be due to invalid IL or missing references)
		//IL_0023: Unknown result type (might be due to invalid IL or missing references)
		PopupWindow component = go.GetComponent<PopupWindow>();
		if ((Object)(object)component == (Object)null)
        {
            Debug.LogError("WindowManager.Close -> " + go.name + " has not PopupWindow!!!");
        }
		else
		{
			WindowContainer containerByWindow = GetContainerByWindow(component);
			if ((Object)(object)containerByWindow != (Object)null)
			{
				containerByWindow.Close(go, instant);
			}
		}
	}

	public void CloseParent(GameObject go, bool instant = false)
	{
		GameObject gameObject = ((Component)go.GetComponentInParent<PopupWindow>()).gameObject;
		Close(gameObject, instant);
	}

	public void CloseByWindowNode(string node)
	{
		if (!WindowNodeDict.TryGetValue(node, out var value))
		{
			return;
		}
		for (int num = value.Count - 1; num >= 0; num--)
		{
			PopupWindow popupWindow = value[num];
			if (num == 0)
			{
				Close(((Component)popupWindow).gameObject);
			}
			else
			{
				Close(((Component)popupWindow).gameObject, instant: true);
			}
		}
	}

	public bool HasWindowPopup()
	{
		foreach (WindowContainer mWindowContainer in mWindowContainers)
		{
			if (mWindowContainer.HasWindowPopup())
			{
				return true;
			}
		}
		return false;
	}

	public bool HasWindowType(WindowType windowType)
	{
		foreach (WindowContainer mWindowContainer in mWindowContainers)
		{
			if (mWindowContainer.HasWindowType(windowType))
			{
				return true;
			}
		}
		return false;
	}

	public PopupWindow GetTopWindow()
	{
		foreach (WindowContainer mWindowContainer in mWindowContainers)
		{
			PopupWindow topWindow = mWindowContainer.GetTopWindow();
			if ((Object)(object)topWindow != (Object)null)
			{
				return topWindow;
			}
		}
		return null;
	}

	public PopupWindow GetLastWindowWithIgnore(HashSet<WindowType> ignore)
	{
		foreach (WindowContainer mWindowContainer in mWindowContainers)
		{
			PopupWindow lastWindowWithIgnore = mWindowContainer.GetLastWindowWithIgnore(ignore);
			if ((Object)(object)lastWindowWithIgnore != (Object)null && lastWindowWithIgnore.WindowType != WindowType.None)
			{
				return lastWindowWithIgnore;
			}
		}
		return null;
	}

	public PopupWindow GetWindow(string windowName)
	{
		foreach (WindowContainer mWindowContainer in mWindowContainers)
		{
			PopupWindow window = mWindowContainer.GetWindow(windowName);
			if ((Object)(object)window != (Object)null)
			{
				return window;
			}
		}
		return null;
	}

    void IWindowContainerManager.AddContainer(WindowContainer container) { AddContainer(container); }
    void IWindowContainerManager.RemoveContainer(WindowContainer container) { RemoveContainer(container); }
}

}
