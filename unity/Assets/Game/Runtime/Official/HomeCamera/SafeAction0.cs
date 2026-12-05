// Complete current zero-argument sibling of the shared callback class.
using System;
using System.Collections.Generic;
namespace Zjcs.Official.HomeCamera
{
public class SafeAction
{
	private readonly HashSet<Action> mActionSet = new HashSet<Action>();

	private readonly Stack<List<Action>> mStack = new Stack<List<Action>>();

	private List<Action> PopList()
	{
		if (mStack.Count > 0)
		{
			return mStack.Pop();
		}
		return new List<Action>();
	}

	private void PushList(List<Action> list)
	{
		mStack.Push(list);
	}

	public void AddListener(Action action)
	{
		mActionSet.Add(action);
	}

	public void RemoveListener(Action action)
	{
		mActionSet.Remove(action);
	}

	public void ClearListener()
	{
		mActionSet.Clear();
	}

	public void Invoke()
	{
		if (mActionSet.Count == 0)
		{
			return;
		}
		List<Action> list = PopList();
		list.Clear();
		list.AddRange(mActionSet);
		foreach (Action item in list)
		{
			try
			{
				item();
			}
			catch (Exception exception)
			{
				UnityEngine.Debug.LogException(exception);
			}
		}
		list.Clear();
		PushList(list);
	}

	public static SafeAction operator +(SafeAction safeAction, Action action)
	{
		safeAction.AddListener(action);
		return safeAction;
	}

	public static SafeAction operator -(SafeAction safeAction, Action action)
	{
		safeAction.RemoveListener(action);
		return safeAction;
	}
}
}
