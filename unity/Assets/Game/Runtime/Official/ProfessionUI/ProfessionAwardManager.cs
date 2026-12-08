// Original award routing and history; an explicit scene owns packet data and synchronization.
namespace Zjcs.Official.ProfessionUI {
using System;
using System.Collections.Generic;

public class ProfessionAwardManager<T>
{
    private readonly Action<T> syncAward;
    private readonly Func<T, int> sourceOperate;
	public enum AwardHandlerPriority
	{
		None = -1,
		Lowest,
		Low,
		Medium,
		High,
		Highest
	}



	private Dictionary<AwardHandlerPriority, List<Func<T, bool>>> mAwardHandlers = new Dictionary<AwardHandlerPriority, List<Func<T, bool>>>();

	private List<T> mMsgList = new List<T>();

	private List<AwardHandlerPriority> mPriorityList = new List<AwardHandlerPriority>();

	private Dictionary<AwardHandlerPriority, List<Func<T, bool>>> mSyncAwardDataHandlers = new Dictionary<AwardHandlerPriority, List<Func<T, bool>>>();


	public ProfessionAwardManager(Action<T> syncAward, Func<T, int> sourceOperate)
    {
        this.syncAward = syncAward ?? throw new ArgumentNullException(nameof(syncAward));
        this.sourceOperate = sourceOperate ?? throw new ArgumentNullException(nameof(sourceOperate));
		mPriorityList = new List<AwardHandlerPriority>(Enum.GetValues(typeof(AwardHandlerPriority)) as AwardHandlerPriority[]);
		mPriorityList.Sort((AwardHandlerPriority l, AwardHandlerPriority r) => r - l);
	}

	public void Award(T msg)
	{
		if (ShouldSyncAwardData(msg))
		{
			syncAward(msg);
		}
		ShowAward(msg);
	}

	public void ShowAward(T msg)
	{
		bool flag = false;
		foreach (AwardHandlerPriority mPriority in mPriorityList)
		{
			List<Func<T, bool>> handles = GetHandles(mPriority);
			if (handles == null)
			{
				continue;
			}
			foreach (Func<T, bool> item in handles)
			{
				if (item(msg))
				{
					flag = true;
					break;
				}
			}
			if (flag)
			{
				break;
			}
		}
		if (!flag)
		{
			mMsgList.Add(msg);
		}
	}

	private List<Func<T, bool>> GetHandles(AwardHandlerPriority priority)
	{
		mAwardHandlers.TryGetValue(priority, out var value);
		return value;
	}

	public void RegisterHandler(Func<T, bool> handler, AwardHandlerPriority priority = AwardHandlerPriority.Medium)
	{
		if (!mAwardHandlers.TryGetValue(priority, out var value))
		{
			value = new List<Func<T, bool>>();
			mAwardHandlers.Add(priority, value);
		}
		value.Add(handler);
		HandleHistoryAward(handler);
	}

	private void HandleHistoryAward(Func<T, bool> handler)
	{
		int i = 0;
		for (int num = mMsgList.Count; i < num; i++)
		{
			if (handler(mMsgList[i]))
			{
				if (num != mMsgList.Count)
				{
					HandleHistoryAward(handler);
					break;
				}
				mMsgList.RemoveAt(i);
				i--;
				num--;
			}
		}
	}

	public void RemoveHandler(Func<T, bool> handler)
	{
		using Dictionary<AwardHandlerPriority, List<Func<T, bool>>>.Enumerator enumerator = mAwardHandlers.GetEnumerator();
		while (enumerator.MoveNext() && !enumerator.Current.Value.Remove(handler))
		{
		}
	}

	public void HandlePlayerAwardMsgListByType(int sourceOperate, ref List<T> result)
	{
		if (result == null)
		{
			return;
		}
		result.Clear();
		int i = 0;
		for (int num = mMsgList.Count; i < num; i++)
		{
			T playerAwardMsg = mMsgList[i];
			if (this.sourceOperate(playerAwardMsg) == sourceOperate)
			{
				result.Add(playerAwardMsg);
				mMsgList.RemoveAt(i);
				i--;
				num--;
			}
		}
	}

	public List<T> GetPlayerAwardMsgListByMatch(Predicate<T> match)
	{
		return mMsgList.FindAll(match);
	}

	public void RegisterSyncAwardDataHandler(Func<T, bool> handler, AwardHandlerPriority priority = AwardHandlerPriority.Medium)
	{
		if (handler != null)
		{
			if (!mSyncAwardDataHandlers.TryGetValue(priority, out var value))
			{
				value = new List<Func<T, bool>>();
				mSyncAwardDataHandlers.Add(priority, value);
			}
			if (!value.Contains(handler))
			{
				value.Add(handler);
			}
		}
	}

	public void RemoveSyncAwardDataHandler(Func<T, bool> handler)
	{
		if (handler == null)
		{
			return;
		}
		using Dictionary<AwardHandlerPriority, List<Func<T, bool>>>.Enumerator enumerator = mSyncAwardDataHandlers.GetEnumerator();
		while (enumerator.MoveNext() && !enumerator.Current.Value.Remove(handler))
		{
		}
	}

	private bool ShouldSyncAwardData(T msg)
	{
		foreach (AwardHandlerPriority mPriority in mPriorityList)
		{
			if (!mSyncAwardDataHandlers.TryGetValue(mPriority, out var value) || value == null)
			{
				continue;
			}
			int i = 0;
			for (int count = value.Count; i < count; i++)
			{
				if (!value[i](msg))
				{
					return false;
				}
			}
		}
		return true;
	}
}

}
