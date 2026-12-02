// Original PlayerAchievementRecordDataWrap queries and sequential updates.
// Mongo synchronization and diagnostics are supplied by the local owner.
using System;
namespace Zjcs.Official.AchievementRules
{
public sealed class OfficialAchievementRewardRecord
{
    public int CanRewardsMaxIndex = -1, GotRewardMaxIndex = -1;
    readonly Action<string> reportError;
    public OfficialAchievementRewardRecord(Action<string> reportError = null) { this.reportError = reportError; }
public bool IsCanGetReward(int index)
	{
		if (index > CanRewardsMaxIndex)
		{
			return false;
		}
		return !IsAlreadyGotReward(index);
	}
public bool IsAlreadyGotReward(int index)
	{
		return index <= GotRewardMaxIndex;
	}
public bool IsAnyCanGetReward()
	{
		return CanRewardsMaxIndex > GotRewardMaxIndex;
	}
public bool TryAddGotRewardByIndex(long playerId, int index)
	{
		if (!IsCanGetReward(index))
		{
			return false;
		}
		if (GotRewardMaxIndex + 1 != index)
		{
			reportError?.Invoke("Non-sequential achievement reward: player=" + playerId + ", next=" + (GotRewardMaxIndex + 1) + ", requested=" + index);
			return false;
		}
		GotRewardMaxIndex = index;
		return true;
	}
public bool TrySetCanRewardsMaxIndex(int maxIndex)
	{
		if (CanRewardsMaxIndex == maxIndex)
		{
			return false;
		}
		CanRewardsMaxIndex = maxIndex;
		return true;
	}
}
}
