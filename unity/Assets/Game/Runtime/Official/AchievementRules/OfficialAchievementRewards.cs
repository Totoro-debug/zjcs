using System;
using System.Collections.Generic;

namespace Zjcs.Official.AchievementRules
{
public sealed class AchievementRecordData
{
    public int CanRewardsMaxIndex=-1;
    public int GotRewardMaxIndex=-1;
    public static implicit operator PlayerAchievementRecordDataWrap(AchievementRecordData value)
        =>value==null?null:new PlayerAchievementRecordDataWrap(value);
}
public sealed class PlayerAchievementRecordDataWrap
{
    private readonly AchievementRecordData data;
    private readonly AchievementLogger Log;
    public PlayerAchievementRecordDataWrap(AchievementRecordData data,Action<string> reportError=null)
    {this.data=data??throw new ArgumentNullException(nameof(data));Log=new AchievementLogger(reportError);}
    public int CanRewardsMaxIndex {get=>data.CanRewardsMaxIndex;set=>data.CanRewardsMaxIndex=value;}
    public int GotRewardMaxIndex {get=>data.GotRewardMaxIndex;set=>data.GotRewardMaxIndex=value;}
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
			GLoggerErrorInterpolatedStringHandler message = new GLoggerErrorInterpolatedStringHandler(90, 3, out var enabled);
			if (enabled)
			{
				message.AppendLiteral("PlayerAchievement.TryAddGotRewardId -> PlayerId = ");
				message.AppendFormatted(playerId, 0, null, "playerId");
				message.AppendLiteral(", next reward id = ");
				message.AppendFormatted(GotRewardMaxIndex + 1, 0, null, "GotRewardMaxIndex + 1");
				message.AppendLiteral(", is not target id = ");
				message.AppendFormatted(index, 0, null, "index");
			}
			Log.Error(ref message, null, "TryAddGotRewardByIndex", "/Volumes/Data/Projects/idleXX_cn_release_android/Shared/GameServer/Common/Player/PlayerAchievement.cs", 37);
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
public sealed class PlayerAchievementDataWrap
{
    public long PlayerId;
    public AchievementType AchievementType;
    public readonly Dictionary<int,PlayerAchievementRecordDataWrap> GroupRecords=new Dictionary<int,PlayerAchievementRecordDataWrap>();
    public static PlayerAchievementDataWrap CreateNew()=>new PlayerAchievementDataWrap();
}
public sealed class PlayerAchievement
{
    private readonly PlayerAchievementDataWrap data;
    private PlayerAchievement(PlayerAchievementDataWrap data){this.data=data;}
    public static implicit operator PlayerAchievement(PlayerAchievementDataWrap data)=>new PlayerAchievement(data);
    public long PlayerId {get=>data.PlayerId;set=>data.PlayerId=value;}
    public AchievementType AchievementType {get=>data.AchievementType;set=>data.AchievementType=value;}
    public Dictionary<int,PlayerAchievementRecordDataWrap> GroupRecords=>data.GroupRecords;
    public PlayerAchievementRecordDataWrap GetGroupRecord(int groupId)
	{
		if (!GroupRecords.TryGetValue(groupId, out var value))
		{
			value = (GroupRecords[groupId] = new AchievementRecordData
			{
				CanRewardsMaxIndex = -1,
				GotRewardMaxIndex = -1
			});
		}
		return value;
	}
}

// Original state transitions only. The host commits inventory, role records and
// request receipts atomically, then delivers the original notifications.
public sealed class AchievementRewardPlayer
{
    private readonly AchievementRawInfoParser parser;
    private readonly HashSet<AchievementType> showAllInSameType;
    public readonly long Id;
    public readonly Dictionary<AchievementType,PlayerAchievement> AchievementManager=new Dictionary<AchievementType,PlayerAchievement>();
    public event Action<int> OnRecordAlreadyGotAchievementReward;
    public event Action<int> OnRecordAlreadyGotAchievementRewardByGroupId;
    public event Action OnRecordAlreadyGotAchievementRewardBatch;
    public event Action<AchievementDataKey> OnUpdateAchievementData;
    public AchievementRewardPlayer(long id,AchievementRawInfoParser parser,IEnumerable<AchievementType> showAllInSameType)
    {
        Id=id;this.parser=parser??throw new ArgumentNullException(nameof(parser));
        this.showAllInSameType=new HashSet<AchievementType>(showAllInSameType??throw new ArgumentNullException(nameof(showAllInSameType)));

    }
    public bool IsCanGetAchievementReward(AchievementInfo info)
	{
		if (AchievementManager.TryGetValue(info.AchievementType, out var obj))
		{
			return obj.GetGroupRecord(info.Group).IsCanGetReward(info.Index);
		}
		return false;
	}

public bool IsAlreadyGotAchievementReward(AchievementInfo info)
	{
		if (AchievementManager.TryGetValue(info.AchievementType, out var obj))
		{
			return obj.GetGroupRecord(info.Group).IsAlreadyGotReward(info.Index);
		}
		return false;
	}

public bool IsAnyCanGetAchievementReward(List<AchievementDataKey> dataKeys)
	{
		foreach (AchievementDataKey dataKey in dataKeys)
		{
			if (IsAnyCanGetAchievementReward(dataKey))
			{
				return true;
			}
		}
		return false;
	}

public bool IsAnyCanGetAchievementReward(AchievementDataKey dataKey)
	{
		if (AchievementManager.TryGetValue(dataKey.AchievementType, out var obj) && obj.GetGroupRecord(parser.GetAchievementKeyToGroup(dataKey)).IsAnyCanGetReward())
		{
			return true;
		}
		return false;
	}

public bool TryGetCanGetAchievementRewardMaxIndex(int groupId, out int maxCanRewardIndex)
	{
		maxCanRewardIndex = -1;
		if (!parser.TryGetAchievementGroupToKey(groupId, out var result))
		{
			return false;
		}
		if (AchievementManager.TryGetValue(result.AchievementType, out var obj))
		{
			PlayerAchievementRecordDataWrap groupRecord = obj.GetGroupRecord(parser.GetAchievementKeyToGroup(result));
			if (groupRecord.IsAnyCanGetReward())
			{
				maxCanRewardIndex = groupRecord.CanRewardsMaxIndex;
				return true;
			}
		}
		return false;
	}

public int TryRecordAlreadyGotAchievementReward(int groupId, int count, out HashSet<int> gotRewardIds, out List<Dictionary<int, long>> rewards, bool needInvoke = true)
	{
		AchievementDataKey achievementGroupToKey = parser.GetAchievementGroupToKey(groupId);
		gotRewardIds = new HashSet<int>();
		rewards = new List<Dictionary<int, long>>();
		if (!AchievementManager.TryGetValue(achievementGroupToKey.AchievementType, out var obj))
		{
			return 1221;
		}
		PlayerAchievementRecordDataWrap groupRecord = obj.GetGroupRecord(groupId);
		if (!groupRecord.IsAnyCanGetReward())
		{
			return 1220;
		}
		AchievementRawInfoParser achievementRawInfoParser = parser;
		int num = groupRecord.GotRewardMaxIndex + 1;
		count = ((count >= 0) ? Math.Min(count, groupRecord.CanRewardsMaxIndex - num + 1) : (groupRecord.CanRewardsMaxIndex - num + 1));
		for (int i = 0; i < count; i++)
		{
			int num2 = num + i;
			if (num2 > groupRecord.CanRewardsMaxIndex)
			{
				break;
			}
			AchievementInfo achievementInfoByGroupAndIndex = achievementRawInfoParser.GetAchievementInfoByGroupAndIndex(groupId, num2);
			if (achievementInfoByGroupAndIndex.IsInvalid || !groupRecord.TryAddGotRewardByIndex(Id, num2))
			{
				break;
			}
			gotRewardIds.Add(achievementInfoByGroupAndIndex.Id);
			rewards.Add(new Dictionary<int, long>(achievementInfoByGroupAndIndex.Reward));
			if (needInvoke)
			{
				OnRecordAlreadyGotAchievementReward?.Invoke(num2);
			}
		}
		if (needInvoke)
		{
			OnRecordAlreadyGotAchievementRewardByGroupId?.Invoke(groupId);
		}
		return 0;
	}

public void FireOnRecordAlreadyGotAchievementRewardBatch()
	{
		OnRecordAlreadyGotAchievementRewardBatch?.Invoke();
	}

public void FireOnUpdateAchievementData(AchievementDataKey dataKey)
	{
		OnUpdateAchievementData?.Invoke(dataKey);
	}

public void RecordAchievementRewardByMaxIndex(AchievementDataKey dataKey, int maxIndex)
	{
		if (maxIndex < 0)
		{
			return;
		}
		int groupId = parser.GetAchievementKeyToGroup(dataKey);
		if (groupId > 0)
		{
			if (!AchievementManager.TryGetValue(dataKey.AchievementType, out var obj))
			{
				obj = PlayerAchievementDataWrap.CreateNew();
				obj.PlayerId = Id;
				obj.AchievementType = dataKey.AchievementType;
				obj.GroupRecords.Add(groupId, new AchievementRecordData());
				AchievementManager.Add(dataKey.AchievementType, obj);
			}
			if (obj.GetGroupRecord(groupId).TrySetCanRewardsMaxIndex(maxIndex))
			{
				FireOnUpdateAchievementData(dataKey);
			}
		}
	}

public void RecordAchievementRewardByDict(Dictionary<AchievementDataKey, int> achievementRewardsDict)
	{
		foreach (KeyValuePair<AchievementDataKey, int> item in achievementRewardsDict)
		{
			RecordAchievementRewardByMaxIndex(item.Key, item.Value);
		}
	}

public bool TryResetAchievementGroupRecord(AchievementDataKey dataKey)
	{
		int groupId = parser.GetAchievementKeyToGroup(dataKey);
		if (groupId <= 0)
		{
			return false;
		}
		if (!AchievementManager.TryGetValue(dataKey.AchievementType, out var obj))
		{
			return false;
		}
		PlayerAchievementRecordDataWrap groupRecord = obj.GetGroupRecord(groupId);
		if (groupRecord.CanRewardsMaxIndex < 0 && groupRecord.GotRewardMaxIndex < 0)
		{
			return false;
		}
		groupRecord.CanRewardsMaxIndex = -1;
		groupRecord.GotRewardMaxIndex = -1;
		FireOnUpdateAchievementData(dataKey);
		return true;
	}
    public void ApplySuccessfulClaimResponse(int groupId, int count, bool receiveSameType, bool needInvoke = true)
	{
		AchievementRawInfoParser achievementRawInfoParser = parser;
		AchievementDataKey achievementGroupToKey = achievementRawInfoParser.GetAchievementGroupToKey(groupId);
		List<Dictionary<int, long>> rewards;
		if (showAllInSameType.Contains(achievementGroupToKey.AchievementType) | receiveSameType)
		{
			int num = count;
			{
				foreach (AchievementDataKey item in achievementRawInfoParser.GetAchievementDataKeysBySameType(achievementGroupToKey))
				{
					TryRecordAlreadyGotAchievementReward(parser.GetAchievementKeyToGroup(item), count, out var gotRewardIds, out rewards, needInvoke);
					if (count > 0)
					{
						num -= gotRewardIds.Count;
						if (num <= 0)
						{
							break;
						}
					}
				}
				return;
			}
		}
		TryRecordAlreadyGotAchievementReward(groupId, count, out var _, out rewards, needInvoke);
	}
}
}
