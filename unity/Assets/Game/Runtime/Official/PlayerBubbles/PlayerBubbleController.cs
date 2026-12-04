// Complete current original source; see player-bubble-core receipt.
using Zjcs.Official.ProfessionUI;
namespace Zjcs.Official.PlayerBubbles
{
using System.Collections.Generic;
using UnityEngine;

public class PlayerBubbleController : MonoBehaviour
{
	private List<PlayerBubbleBase> mBubbleList = new List<PlayerBubbleBase>();

	private PlayerBubbleBase mCurrentBubble;

	public bool CanPlayBubble(PlayerBubblePriority priority, bool isTrigger)
	{
		if ((Object)(object)mCurrentBubble == (Object)null)
		{
			return true;
		}
		if (priority >= mCurrentBubble.Priority)
		{
			return true;
		}
		return !isTrigger;
	}

	public void PlayBubble(PlayerBubbleBase bubble)
	{
		if ((Object)(object)mCurrentBubble == (Object)null)
		{
			DoPlayBubble(bubble);
		}
		else if (bubble.Priority >= mCurrentBubble.Priority)
		{
			PlayerBubbleBase playerBubbleBase = mCurrentBubble;
			DoPlayBubble(bubble);
			if (playerBubbleBase.State == PlayerBubbleState.Hide)
			{
				playerBubbleBase.Stop(instant: true);
			}
			else
			{
				playerBubbleBase.Pause();
			}
		}
		else if (!bubble.Trigger)
		{
			AddBubble(bubble);
		}
	}

	public void StopBubble(PlayerBubbleBase bubble, bool instant = false)
	{
		instant = instant || (Object)(object)mCurrentBubble != (Object)(object)bubble;
		bubble.Stop(instant);
	}

	private void DoPlayBubble(PlayerBubbleBase bubble)
	{
		mCurrentBubble = bubble;
		AddBubble(bubble);
		bubble.Play();
	}

	private void AddBubble(PlayerBubbleBase bubble)
	{
		bubble.OnStop += OnBubbleStop;
		if (mBubbleList.Count == 0)
		{
			mBubbleList.Add(bubble);
			return;
		}
		for (int i = 0; i < mBubbleList.Count; i++)
		{
			if (bubble.Priority >= mBubbleList[i].Priority)
			{
				mBubbleList.Insert(i, bubble);
				break;
			}
			if (i == mBubbleList.Count - 1)
			{
				mBubbleList.Add(bubble);
				break;
			}
		}
	}

	private void OnBubbleStop(PlayerBubbleBase bubble)
	{
		bubble.OnStop -= OnBubbleStop;
		mBubbleList.Remove(bubble);
		if ((Object)(object)bubble == (Object)(object)mCurrentBubble)
		{
			mCurrentBubble = null;
			TryShowNextBubble();
		}
	}

	private void TryShowNextBubble()
	{
		if (mBubbleList.Count > 0)
		{
			mCurrentBubble = mBubbleList[0];
			mCurrentBubble.Play();
		}
	}
}
}
