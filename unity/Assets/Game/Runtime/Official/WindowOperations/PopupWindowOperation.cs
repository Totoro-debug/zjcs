// Migrated selected source; see current-window-queue-source-manifest.json.
using Object = UnityEngine.Object;
using Zjcs.Official.StoryPlayables;
using PopupWindow = Zjcs.Official.World.Map13MiniMapWindows.PopupWindow;

namespace Zjcs.Official.WindowOperations
{
using Object = UnityEngine.Object;
using System;
using UnityEngine;

public class PopupWindowOperation : CustomYieldInstruction
{
	private readonly IWindowQueuePriorityProvider priorityProvider;
	public GameObject GameObject;

	private PopupWindow mPopupWindw;

	public GAction<GameObject> InitMethod;

	public GAction<GameObject> OnComplete = new GAction<GameObject>();

	public GAction<PopupWindowOperationResult> OnAfterDoneComplete = new GAction<PopupWindowOperationResult>();

	public string WindowNode;

	public PopupWindow PopupWindow
	{
		get
		{
			if ((Object)(object)mPopupWindw == (Object)null)
			{
				mPopupWindw = GameObject.GetComponent<PopupWindow>();
			}
			return mPopupWindw;
		}
	}

	public string WindowName { get; private set; }

	public string WindowPath { get; private set; }

	public bool IsDuplicate { get; private set; }

	public bool Instant { get; private set; }

	public bool IsQueue { get; private set; }

	public WindowLifeType LifeType { get; set; }

	public int FrameCount { get; private set; }

	public int Priority { get; private set; }

	public bool AutoAdjustByWindowContext { get; private set; }

	public bool IsDone { get; private set; }

	public override bool keepWaiting => !IsDone;

	public PopupWindowOperation()
	{
	}

	public PopupWindowOperation(string windowPath, Action<GameObject> initMethod, bool instant, WindowLifeType lifeType, string node, bool autoAdjustByWindowContext, IWindowQueuePriorityProvider priorityProvider)
	{
		this.priorityProvider = priorityProvider;
		WindowPath = windowPath;
		WindowName = System.IO.Path.GetFileName(windowPath);
		InitMethod = initMethod;
		Instant = instant;
		LifeType = lifeType;
		WindowNode = node;
		AutoAdjustByWindowContext = autoAdjustByWindowContext;
		IsDone = false;
		FrameCount = Time.frameCount;
		SetQueuePriority();
	}

	private void SetQueuePriority()
	{
		WindowPrioritySetting windowPrioritySetting = priorityProvider?.GetPrioritySetting(WindowName);
		if (windowPrioritySetting == null)
		{
			IsQueue = false;
			return;
		}
		IsQueue = true;
		Priority = windowPrioritySetting.Priority;
	}

	public void Done(PopupWindowOperationResult result)
	{
		if (IsDone)
		{
			Debug.LogWarning("Original window operation completed more than once: " + WindowName);
		}
		else
		{
			IsDone = true;
			if (result == PopupWindowOperationResult.Success)
			{
				OnComplete.SafeInvoke(GameObject);
			}
			OnAfterDoneComplete.SafeInvoke(result);
		}
	}

	public void Forget()
	{
	}
}

}
