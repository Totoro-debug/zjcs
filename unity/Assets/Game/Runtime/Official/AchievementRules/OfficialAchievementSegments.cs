using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using Newtonsoft.Json;

namespace Zjcs.Official.AchievementRules
{
public enum AchievementType
{
	None = 0,
	SubRankUp = 1,
	LevelUp = 2,
	DemonBattlefield = 3,
	CostItem = 4,
	GetItem = 5,
	SkillScoreCount = 6,
	SkillGacha = 7,
	OpenElementChestCount = 8,
	MapProgress = 9,
	MapGroupProgress = 10,
	StageWinCount = 11,
	ShopScoreCount = 12,
	PreciousChestScoreCount = 13,
	TreasureLevelCount = 14,
	TreasureStarCount = 15,
	GemMergeCount = 16,
	EquipSplitCount = 17,
	VoidFissureAwardCount = 19,
	SkillGachaScoreCount = 20,
	MaxCombatRating = 21,
	DailyDungeonGetRewardCount = 22,
	TeamChallengeJoin = 23,
	TeamChallengeGuess = 24,
	DailyDungeonPersonalGrade = 25,
	SkillMaxLevel = 26,
	NpcFriendshipLevel = 27,
	LegionFightJoinBattleCount = 28,
	NpcAdventureNode = 29,
	NpcAdventureTravelFinishedCount = 30,
	MapGalaxyLayer = 31,
	CombatRatingTop = 50,
	DemonBattlefieldTop = 51,
	NpcAdventureNodeTop = 52,
	MapProgressInAdventure = 53,
	LegionBossBattleCount = 54,
	LegionBossProgressTop = 55,
	TotalProfessionLevel = 56,
	DailyDungeonGradeTop = 57,
	MopUpBreak = 58,
	FriendGachaScoreCount = 59,
	SkillSeniorGachaScoreCount = 60,
	SkillSeniorGacha = 61,
	FriendGacha = 62,
	CookingLearnedCount = 64,
	PetGacha = 65,
	PetGachaScoreCount = 66,
	PetMaxLevel = 67,
	PetGroupMaxCombatRating = 68,
	ArenaChallengeCount = 69,
	JoinSecretAreaDayCount = 70,
	TreasureTimeSandCostItem = 71,
	PetMaxAbility = 72,
	PetMaxExpCost = 73,
	JoinJointStrikeDayCount = 74,
	AstrologicalScoreCount = 75,
	AllMapGroupProgressTop = 76,
	StarGodNpcFriendshipLevel = 77,
	PreciousChestGacha = 88,
	SkillEnhancedGachaScoreCount = 89,
	SkillEnhancedGacha = 90
}

public interface IAchievementData
{
	AchievementDataKey AchievementDataKey { get; }

	IAchievementData GenerateCycleData(int index, IReadOnlyList<IAchievementData> achievementDatas);
}

public abstract class AchievementDataBase : IAchievementData
{
	public AchievementDataKey AchievementDataKey { get; set; }

	public AchievementType Type => AchievementDataKey.AchievementType;

	public abstract IAchievementData GenerateCycleData(int index, IReadOnlyList<IAchievementData> achievementDatas);
}

public abstract class AchievementDataCountTypeBase : AchievementDataBase
{
	public abstract long GetCount();
}

public class AchievementDataTreasureStarCount : AchievementDataCountTypeBase
{
	public long Count;

	public override long GetCount()
	{
		return Count;
	}

	public override IAchievementData GenerateCycleData(int index, IReadOnlyList<IAchievementData> achievementDatas)
	{
		if (achievementDatas.Any((IAchievementData itr) => !(itr is AchievementDataTreasureStarCount)))
		{
			return null;
		}
		long count = Count + AchievementInfo.GetGenerateCycleValue(index, achievementDatas.Select((IAchievementData itr) => (itr as AchievementDataTreasureStarCount).Count).ToArray());
		return new AchievementDataTreasureStarCount
		{
			Count = count
		};
	}
}

public class AchievementDataTreasureTimeSandCostItem : AchievementDataBase
{
	public long Count;

	public override IAchievementData GenerateCycleData(int index, IReadOnlyList<IAchievementData> achievementDatas)
	{
		if (achievementDatas.Any((IAchievementData itr) => !(itr is AchievementDataTreasureTimeSandCostItem)))
		{
			return null;
		}
		long count = Count + AchievementInfo.GetGenerateCycleValue(index, achievementDatas.Select((IAchievementData itr) => (itr as AchievementDataTreasureTimeSandCostItem).Count).ToArray());
		return new AchievementDataTreasureTimeSandCostItem
		{
			Count = count
		};
	}
}

public class AchievementSegment
{
	private readonly AchievementRawInfo[] mRawInfos;

	private readonly IAchievementData[] mDatas;

	public int StartIndex { get; }

	public int Count { get; }

	public IReadOnlyList<AchievementRawInfo> RawInfos => mRawInfos;

	public IReadOnlyList<IAchievementData> Datas => mDatas;

	public IAchievementData EndData { get; }

	public bool IsCycle => mDatas != null;

	public AchievementSegment(int startIndex, int count, AchievementRawInfo[] rawInfos, IAchievementData[] datas, IAchievementData endData)
	{
		StartIndex = startIndex;
		Count = count;
		mRawInfos = rawInfos;
		mDatas = datas;
		EndData = endData;
	}

	public AchievementRawInfo GetRawInfo(int localIndex)
	{
		if (!IsCycle)
		{
			return mRawInfos[localIndex];
		}
		return mRawInfos[localIndex % mRawInfos.Length];
	}

	public IAchievementData GenerateData(int localIndex)
	{
		if (!IsCycle)
		{
			return mRawInfos[localIndex].AchievementData;
		}
		return mDatas[0].GenerateCycleData(localIndex + 1, mDatas);
	}
}

public struct AchievementInfo : IComparable<AchievementInfo>, IEquatable<AchievementInfo>
{
	public static readonly AchievementInfo sEmpty = new AchievementInfo(0, 0, null);

	public const int kGroupIdBit = 12;

	public const int kGroupIdMaxValue = 4095;

	public const int kAutoGenerateIdBit = 20;

	public const int kMaxGenerateIdMax = 1048575;

	public int Index { get; private set; }

	public int RawId { get; private set; }

	public IAchievementData AchievementData { get; private set; }

	[JsonIgnore]
	private readonly AchievementRawInfo Info => owner.Get(RawId);
	private readonly AchievementRawInfoParser owner;

	public int Id => GroupAndIndexToId(Group, Index);

	public int Group => Info.Group;

	public AchievementType AchievementType => Info.AchievementType;

	public Dictionary<int, long> Reward => Info.Reward;

	public AchievementDataKey AchievementDataKey => AchievementData.AchievementDataKey;



	public bool IsValid => RawId >= 0;

	public bool IsInvalid => !IsValid;

	public AchievementInfo(int rawId, int index, IAchievementData achievementData, AchievementRawInfoParser owner = null)
	{
		this.owner = owner;
		RawId = rawId;
		Index = index;
		AchievementData = achievementData;
	}

	public static int GroupAndIndexToId(int groupId, int index)
	{
		return (index << 12) | (groupId & 0xFFF);
	}

	public static (int groupId, int index) GetGroupAndIndex(int id)
	{
		return (groupId: id & 0xFFF, index: (int)((uint)id >> 12));
	}

	public int GetLastId()
	{
		return GroupAndIndexToId(Group, Index - 1);
	}

	public int GetNext()
	{
		return GroupAndIndexToId(Group, Index + 1);
	}

	public static int GetGenerateCycleValue(int index, int[] values)
	{
		int num = values.Length - 1;
		int num2 = index / num;
		int num3 = index % num;
		int num4 = 0;
		for (int i = 1; i < num + 1; i++)
		{
			num4 += values[i] * ((i <= num3) ? (num2 + 1) : num2);
		}
		return num4;
	}

	public static long GetGenerateCycleValue(int index, long[] values)
	{
		int num = values.Length - 1;
		int num2 = index / num;
		int num3 = index % num;
		long num4 = 0L;
		for (int i = 1; i < num + 1; i++)
		{
			num4 += values[i] * ((i <= num3) ? (num2 + 1) : num2);
		}
		return num4;
	}

	public static bool operator ==(AchievementInfo a, AchievementInfo b)
	{
		return a.Id == b.Id;
	}

	public static bool operator !=(AchievementInfo a, AchievementInfo b)
	{
		return a.Id != b.Id;
	}

	public override int GetHashCode()
	{
		return Id;
	}

	public override bool Equals(object obj)
	{
		if (obj is AchievementInfo achievementInfo)
		{
			return Id == achievementInfo.Id;
		}
		return false;
	}

	public bool Equals(AchievementInfo other)
	{
		return Id == other.Id;
	}

	public int CompareTo(AchievementInfo other)
	{
		return Id.CompareTo(other.Id);
	}
}

public struct AchievementInfoReadOnlyList : IReadOnlyList<AchievementInfo>, IEnumerable<AchievementInfo>, IEnumerable, IReadOnlyCollection<AchievementInfo>
{
	public int GroupId { get; }

	public int Count { get; }

	public AchievementRawInfoParser Parser { get; }

	public AchievementInfo this[int index] => Parser.GenerateAchievementInfo(GroupId, index);

	public AchievementInfoReadOnlyList(AchievementRawInfoParser parser, int groupId, int count)
	{
		Parser = parser;
		GroupId = groupId;
		Count = count;
	}

	public IEnumerator<AchievementInfo> GetEnumerator()
	{
		for (int i = 0; i < Count; i++)
		{
			yield return this[i];
		}
	}

	IEnumerator IEnumerable.GetEnumerator()
	{
		return GetEnumerator();
	}
}

// Luban decoding stays in the preparation tool. The original index receives its
// decoded rows and explicit data/key factories; task evaluation belongs to its host.
public sealed class AchievementRawInfo
{
    public IAchievementData AchievementData;
    public readonly int Id, Group, CycleCount;
    public readonly AchievementType AchievementType;
    public readonly string GroupParams, CompleteParams, CycleIncrementParams;
    public readonly Dictionary<int,long> Reward;
    [JsonConstructor]
    public AchievementRawInfo(int id,int group,AchievementType achievementType,string groupParams,
        string completeParams,string cycleIncrementParams,int cycleCount,Dictionary<int,long> reward)
    {
        Id=id;Group=group;AchievementType=achievementType;GroupParams=groupParams;
        CompleteParams=completeParams;CycleIncrementParams=cycleIncrementParams;CycleCount=cycleCount;Reward=reward;
    }
}

public abstract class AchievementDataKey
{
    public abstract AchievementType AchievementType { get; }
    public override bool Equals(object obj)
	{
		if (!(obj is AchievementDataKey achievementDataKey))
		{
			return false;
		}
		return AchievementType == achievementDataKey.AchievementType;
	}
public override int GetHashCode()
	{
		return AchievementType.GetHashCode();
	}
    public override string ToString()=>GetJsonParam();
    public virtual string GetJsonParam()=>JsonUtils.ToJson(this);
}
public sealed class AchievementDataKeyNormal:AchievementDataKey
{
    public AchievementType InnerAchievementType;
    public override AchievementType AchievementType=>InnerAchievementType;
    public static AchievementDataKey None { get; }=new AchievementDataKeyNormal(AchievementType.None);
    public AchievementDataKeyNormal(AchievementType type){InnerAchievementType=type;}
}

public sealed class AchievementRawInfoParser
{
    private readonly Dictionary<int,AchievementRawInfo> configs;
    private readonly Func<AchievementType,string,IAchievementData> readData;
    private readonly Func<AchievementType,string,AchievementDataKey> createKey;
    private readonly AchievementLogger Log;
    public AchievementRawInfoParser(IEnumerable<AchievementRawInfo> rows,
        Func<AchievementType,string,IAchievementData> readData,
        Func<AchievementType,string,AchievementDataKey> createKey,Action<string> reportError=null)
    {
        configs=(rows??throw new ArgumentNullException(nameof(rows))).ToDictionary(row=>row.Id);
        this.readData=readData??throw new ArgumentNullException(nameof(readData));
        this.createKey=createKey??throw new ArgumentNullException(nameof(createKey));
        Log=new AchievementLogger(reportError);

        PostParse();
    }
    public AchievementRawInfo Get(int id)=>configs.TryGetValue(id,out var row)?row:null;

	public Dictionary<(AchievementType, string), AchievementDataKey> AchievementKeyCacheDict = new Dictionary<(AchievementType, string), AchievementDataKey>();

	public Dictionary<AchievementDataKey, int> AchievementKeyToGroupDict = new Dictionary<AchievementDataKey, int>();

	public Dictionary<int, AchievementDataKey> AchievementGroupToKeyDict = new Dictionary<int, AchievementDataKey>();

	public Dictionary<int, AchievementSegment[]> GroupSegments = new Dictionary<int, AchievementSegment[]>();

	public Dictionary<int, int> GroupToInfosCountDict = new Dictionary<int, int>();

	public Dictionary<int, AchievementInfo[]> AchievementKeyToInfosDict;

	public Dictionary<int, AchievementInfo> AchievementDict;

	public Dictionary<AchievementType, List<int>> AchievementTypeToGroupIdsDict = new Dictionary<AchievementType, List<int>>();

	public bool IsCacheAchievementInfos => false;

	private void InitAchievementRawInfo(AchievementRawInfo info, string completeParams)
	{

		info.AchievementData = readData(info.AchievementType, completeParams);
		InjectAchievementDataKey(info);
	}

	private void InjectAchievementDataKey(AchievementType achievementType, IAchievementData achievementData, string groupParams)
	{
		GLoggerErrorInterpolatedStringHandler message;
		bool enabled;
		if (!(achievementData is AchievementDataBase achievementDataBase))
		{
			message = new GLoggerErrorInterpolatedStringHandler(57, 2, out enabled);
			if (enabled)
			{
				message.AppendLiteral("AchievementData is null, AchievementType: ");
				message.AppendFormatted(achievementType, 0, null, "achievementType");
				message.AppendLiteral(", groupParams: ");
				message.AppendFormatted(groupParams, 0, null, "groupParams");
			}
			Log.Error(ref message, null, "InjectAchievementDataKey", "/Volumes/Data/Projects/idleXX_cn_release_android/Shared/GameServer/Common/Parser/Achievement/AchievementInfoParser.cs", 165);
			return;
		}
		if (!AchievementKeyCacheDict.TryGetValue((achievementType, groupParams), out var value))
		{
			value = createKey(achievementType, groupParams);
			if (value == null)
			{
				message = new GLoggerErrorInterpolatedStringHandler(63, 2, out enabled);
				if (enabled)
				{
					message.AppendLiteral("InitAchievementDataKey Failed, AchievementType: ");
					message.AppendFormatted(achievementType, 0, null, "achievementType");
					message.AppendLiteral(", groupParams: ");
					message.AppendFormatted(groupParams, 0, null, "groupParams");
				}
				Log.Error(ref message, null, "InjectAchievementDataKey", "/Volumes/Data/Projects/idleXX_cn_release_android/Shared/GameServer/Common/Parser/Achievement/AchievementInfoParser.cs", 174);
				return;
			}
			AchievementKeyCacheDict[(achievementType, groupParams)] = value;
		}
		achievementDataBase.AchievementDataKey = value;
	}

	private void InjectAchievementDataKey(AchievementRawInfo info)
	{
		InjectAchievementDataKey(info.AchievementType, info.AchievementData, info.GroupParams);
	}

	private void BuildGroupSegments()
	{
		Dictionary<int, List<AchievementRawInfo>> dictionary = new Dictionary<int, List<AchievementRawInfo>>();
		foreach (KeyValuePair<int, AchievementRawInfo> config in configs)
		{
			AchievementRawInfo value = config.Value;
			bool flag = !string.IsNullOrEmpty(value.CycleIncrementParams);
			InitAchievementRawInfo(value, flag ? value.CycleIncrementParams : value.CompleteParams);
			if (!dictionary.TryGetValue(value.Group, out var value2))
			{
				value2 = (dictionary[value.Group] = new List<AchievementRawInfo>());
			}
			value2.Add(value);
		}
		GroupSegments = new Dictionary<int, AchievementSegment[]>(dictionary.Count);
		GroupToInfosCountDict.Clear();
		int num = default;
		List<AchievementRawInfo> list2 = default;
		foreach (KeyValuePair<int, List<AchievementRawInfo>> item in dictionary)
		{
			num = item.Key; list2 = item.Value;
			int num2 = num;
			List<AchievementRawInfo> list3 = list2;
			list3.Sort((AchievementRawInfo a, AchievementRawInfo b) => a.Id - b.Id);
			foreach (AchievementRawInfo item2 in list3)
			{
				RegisterTypeToGroup(item2.AchievementType, num2);
				UpdateAchievementKeyAndGroup(item2, num2);
			}
			List<AchievementSegment> list4 = BuildSegments(num2, list3);
			if (list4.Count != 0)
			{
				AchievementSegment achievementSegment = list4[list4.Count - 1];
				GroupSegments[num2] = list4.ToArray();
				GroupToInfosCountDict[num2] = achievementSegment.StartIndex + achievementSegment.Count;
			}
		}
	}

	private List<AchievementSegment> BuildSegments(int groupId, List<AchievementRawInfo> rows)
	{
		List<AchievementSegment> segments = new List<AchievementSegment>();
		List<AchievementRawInfo> pendingSingles = new List<AchievementRawInfo>();
		List<AchievementRawInfo> cycleRows = new List<AchievementRawInfo>();
		int cycleCount = 0;
		int startIndex = 0;
		foreach (AchievementRawInfo row in rows)
		{
			GLoggerErrorInterpolatedStringHandler message;
			bool enabled;
			if (string.IsNullOrEmpty(row.CycleIncrementParams))
			{
				if (row.CycleCount > 0)
				{
					message = new GLoggerErrorInterpolatedStringHandler(58, 4, out enabled);
					if (enabled)
					{
						message.AppendFormatted("AchievementRawInfoParser", 0, null, "nameof(AchievementRawInfoParser)");
						message.AppendLiteral(".");
						message.AppendFormatted("BuildSegments", 0, null, "nameof(BuildSegments)");
						message.AppendLiteral(" 单档行不能配置 CycleCount，CycleCount 应配在循环段的第一条增量行上，Group:");
						message.AppendFormatted(groupId, 0, null, "groupId");
						message.AppendLiteral(", Id:");
						message.AppendFormatted(row.Id, 0, null, "info.Id");
					}
					Log.Error(ref message, null, "BuildSegments", "/Volumes/Data/Projects/idleXX_cn_release_android/Shared/GameServer/Common/Parser/Achievement/AchievementInfoParser.cs", 247);
					break;
				}
				if (cycleRows.Count > 0 && !FlushSegment())
				{
					break;
				}
				pendingSingles.Add(row);
				continue;
			}
			if (row.CycleCount > 0)
			{
				if (!FlushSegment())
				{
					break;
				}
				if (segments.Count == 0)
				{
					message = new GLoggerErrorInterpolatedStringHandler(31, 4, out enabled);
					if (enabled)
					{
						message.AppendFormatted("AchievementRawInfoParser", 0, null, "nameof(AchievementRawInfoParser)");
						message.AppendLiteral(".");
						message.AppendFormatted("BuildSegments", 0, null, "nameof(BuildSegments)");
						message.AppendLiteral(" 循环段之前没有档位，无法确定基准值，Group:");
						message.AppendFormatted(groupId, 0, null, "groupId");
						message.AppendLiteral(", Id:");
						message.AppendFormatted(row.Id, 0, null, "info.Id");
					}
					Log.Error(ref message, null, "BuildSegments", "/Volumes/Data/Projects/idleXX_cn_release_android/Shared/GameServer/Common/Parser/Achievement/AchievementInfoParser.cs", 265);
					break;
				}
				cycleRows.Add(row);
				cycleCount = row.CycleCount;
				continue;
			}
			if (cycleRows.Count == 0)
			{
				message = new GLoggerErrorInterpolatedStringHandler(49, 4, out enabled);
				if (enabled)
				{
					message.AppendFormatted("AchievementRawInfoParser", 0, null, "nameof(AchievementRawInfoParser)");
					message.AppendLiteral(".");
					message.AppendFormatted("BuildSegments", 0, null, "nameof(BuildSegments)");
					message.AppendLiteral(" 增量行不在循环段内，循环段的第一条增量行必须配置 CycleCount，Group:");
					message.AppendFormatted(groupId, 0, null, "groupId");
					message.AppendLiteral(", Id:");
					message.AppendFormatted(row.Id, 0, null, "info.Id");
				}
				Log.Error(ref message, null, "BuildSegments", "/Volumes/Data/Projects/idleXX_cn_release_android/Shared/GameServer/Common/Parser/Achievement/AchievementInfoParser.cs", 276);
				break;
			}
			cycleRows.Add(row);
		}
		FlushSegment();
		return segments;
		bool FlushSegment()
		{
			GLoggerErrorInterpolatedStringHandler message2;
			bool enabled2;
			if (cycleRows.Count > 0)
			{
				AchievementRawInfo[] array = cycleRows.ToArray();
				cycleRows.Clear();
				int id = array[0].Id;
				int num = cycleCount * array.Length;
				IAchievementData endData = segments[segments.Count - 1].EndData;
				if (endData == null)
				{
					message2 = new GLoggerErrorInterpolatedStringHandler(23, 4, out enabled2);
					if (enabled2)
					{
						message2.AppendFormatted("AchievementRawInfoParser", 0, null, "nameof(AchievementRawInfoParser)");
						message2.AppendLiteral(".");
						message2.AppendFormatted("BuildSegments", 0, null, "nameof(BuildSegments)");
						message2.AppendLiteral(" 循环段的基准值为空，Group:");
						message2.AppendFormatted(groupId, 0, null, "groupId");
						message2.AppendLiteral(", Id:");
						message2.AppendFormatted(id, 0, null, "openerId");
					}
					Log.Error(ref message2, null, "BuildSegments", "/Volumes/Data/Projects/idleXX_cn_release_android/Shared/GameServer/Common/Parser/Achievement/AchievementInfoParser.cs", 298);
					return false;
				}
				IAchievementData[] array2 = new IAchievementData[array.Length + 1];
				array2[0] = endData;
				for (int i = 0; i < array.Length; i++)
				{
					array2[i + 1] = array[i].AchievementData;
				}
				IAchievementData achievementData = endData.GenerateCycleData(num, array2);
				if (achievementData == null)
				{
					message2 = new GLoggerErrorInterpolatedStringHandler(21, 5, out enabled2);
					if (enabled2)
					{
						message2.AppendFormatted("AchievementRawInfoParser", 0, null, "nameof(AchievementRawInfoParser)");
						message2.AppendLiteral(".");
						message2.AppendFormatted("BuildSegments", 0, null, "nameof(BuildSegments)");
						message2.AppendLiteral(" ");
						message2.AppendFormatted(endData.GetType(), 0, null, "baseData.GetType()");
						message2.AppendLiteral("不支持循环增量，Group:");
						message2.AppendFormatted(groupId, 0, null, "groupId");
						message2.AppendLiteral(", Id:");
						message2.AppendFormatted(id, 0, null, "openerId");
					}
					Log.Error(ref message2, null, "BuildSegments", "/Volumes/Data/Projects/idleXX_cn_release_android/Shared/GameServer/Common/Parser/Achievement/AchievementInfoParser.cs", 312);
					return false;
				}
				if (startIndex + num > 1048575)
				{
					message2 = new GLoggerErrorInterpolatedStringHandler(21, 5, out enabled2);
					if (enabled2)
					{
						message2.AppendFormatted("AchievementRawInfoParser", 0, null, "nameof(AchievementRawInfoParser)");
						message2.AppendLiteral(".");
						message2.AppendFormatted("BuildSegments", 0, null, "nameof(BuildSegments)");
						message2.AppendLiteral(" 组内档位数超过");
						message2.AppendFormatted(1048575, 0, null, "AchievementInfo.kMaxGenerateIdMax");
						message2.AppendLiteral("，Group:");
						message2.AppendFormatted(groupId, 0, null, "groupId");
						message2.AppendLiteral(", Id:");
						message2.AppendFormatted(id, 0, null, "openerId");
					}
					Log.Error(ref message2, null, "BuildSegments", "/Volumes/Data/Projects/idleXX_cn_release_android/Shared/GameServer/Common/Parser/Achievement/AchievementInfoParser.cs", 318);
					return false;
				}
				segments.Add(new AchievementSegment(startIndex, num, array, array2, achievementData));
				startIndex += num;
				return true;
			}
			if (pendingSingles.Count > 0)
			{
				AchievementRawInfo[] array3 = pendingSingles.ToArray();
				pendingSingles.Clear();
				if (startIndex + array3.Length > 1048575)
				{
					message2 = new GLoggerErrorInterpolatedStringHandler(21, 5, out enabled2);
					if (enabled2)
					{
						message2.AppendFormatted("AchievementRawInfoParser", 0, null, "nameof(AchievementRawInfoParser)");
						message2.AppendLiteral(".");
						message2.AppendFormatted("BuildSegments", 0, null, "nameof(BuildSegments)");
						message2.AppendLiteral(" 组内档位数超过");
						message2.AppendFormatted(1048575, 0, null, "AchievementInfo.kMaxGenerateIdMax");
						message2.AppendLiteral("，Group:");
						message2.AppendFormatted(groupId, 0, null, "groupId");
						message2.AppendLiteral(", Id:");
						message2.AppendFormatted(array3[0].Id, 0, null, "rawInfos[0].Id");
					}
					Log.Error(ref message2, null, "BuildSegments", "/Volumes/Data/Projects/idleXX_cn_release_android/Shared/GameServer/Common/Parser/Achievement/AchievementInfoParser.cs", 333);
					return false;
				}
				IAchievementData achievementData2 = array3[array3.Length - 1].AchievementData;
				segments.Add(new AchievementSegment(startIndex, array3.Length, array3, null, achievementData2));
				startIndex += array3.Length;
			}
			return true;
		}
	}

	private void RegisterTypeToGroup(AchievementType achievementType, int groupId)
	{
		if (!AchievementTypeToGroupIdsDict.TryGetValue(achievementType, out var value))
		{
			value = (AchievementTypeToGroupIdsDict[achievementType] = new List<int>());
		}
		if (!value.Contains(groupId))
		{
			value.Add(groupId);
		}
	}

	private void UpdateAchievementKeyAndGroup(AchievementRawInfo info, int groupId)
	{
		AchievementDataKey achievementDataKey = info.AchievementData.AchievementDataKey;
		GLoggerErrorInterpolatedStringHandler message;
		bool enabled;
		if (AchievementKeyToGroupDict.TryGetValue(achievementDataKey, out var value))
		{
			if (value != groupId)
			{
				message = new GLoggerErrorInterpolatedStringHandler(53, 3, out enabled);
				if (enabled)
				{
					message.AppendLiteral("AchievementRawInfoParser => dataKey = ");
					message.AppendFormatted(JsonUtils.ToJson(achievementDataKey), 0, null, "JsonUtils.ToJson(dataKey)");
					message.AppendLiteral(", 对应了两个分组Id ");
					message.AppendFormatted(value, 0, null, "tmpGroupId");
					message.AppendLiteral(" 和 ");
					message.AppendFormatted(groupId, 0, null, "groupId");
				}
				Log.Error(ref message, null, "UpdateAchievementKeyAndGroup", "/Volumes/Data/Projects/idleXX_cn_release_android/Shared/GameServer/Common/Parser/Achievement/AchievementInfoParser.cs", 366);
				AchievementKeyToGroupDict[achievementDataKey] = groupId;
			}
		}
		else
		{
			AchievementKeyToGroupDict.Add(achievementDataKey, groupId);
		}
		if (AchievementGroupToKeyDict.TryGetValue(groupId, out var value2))
		{
			if (!value2.Equals(achievementDataKey))
			{
				message = new GLoggerErrorInterpolatedStringHandler(67, 3, out enabled);
				if (enabled)
				{
					message.AppendLiteral("AchievementRawInfoParser => groupId = ");
					message.AppendFormatted(groupId, 0, null, "groupId");
					message.AppendLiteral(", 对应了两个AchievementDataKey ");
					message.AppendFormatted(JsonUtils.ToJson(value2), 0, null, "JsonUtils.ToJson(dataKey2)");
					message.AppendLiteral(" 和 ");
					message.AppendFormatted(JsonUtils.ToJson(achievementDataKey), 0, null, "JsonUtils.ToJson(dataKey)");
				}
				Log.Error(ref message, null, "UpdateAchievementKeyAndGroup", "/Volumes/Data/Projects/idleXX_cn_release_android/Shared/GameServer/Common/Parser/Achievement/AchievementInfoParser.cs", 379);
				AchievementGroupToKeyDict[groupId] = achievementDataKey;
			}
		}
		else
		{
			AchievementGroupToKeyDict.Add(groupId, achievementDataKey);
		}
	}

	private void BuildCachedAchievementInfos()
	{
		int num = 0;
		foreach (int value in GroupToInfosCountDict.Values)
		{
			num += value;
		}
		Dictionary<int, AchievementInfo> dictionary = new Dictionary<int, AchievementInfo>(num);
		Dictionary<int, AchievementInfo[]> dictionary2 = new Dictionary<int, AchievementInfo[]>(GroupSegments.Count);
		int i = default;
		AchievementSegment[] array = default;
		foreach (KeyValuePair<int, AchievementSegment[]> groupSegment in GroupSegments)
		{
			i = groupSegment.Key; array = groupSegment.Value;
			int num2 = i;
			AchievementSegment[] array2 = array;
			AchievementInfo[] array3 = new AchievementInfo[GroupToInfosCountDict[num2]];
			array = array2;
			for (i = 0; i < array.Length; i++)
			{
				AchievementSegment achievementSegment = array[i];
				for (int j = 0; j < achievementSegment.Count; j++)
				{
					AchievementInfo achievementInfo = CreateAchievementInfo(achievementSegment, j);
					array3[achievementInfo.Index] = achievementInfo;
					dictionary.Add(AchievementInfo.GroupAndIndexToId(num2, achievementInfo.Index), achievementInfo);
				}
			}
			dictionary2.Add(num2, array3);
		}
		AchievementDict = dictionary;
		AchievementKeyToInfosDict = dictionary2;
	}

	private AchievementInfo CreateAchievementInfo(AchievementSegment segment, int localIndex)
	{
		AchievementRawInfo rawInfo = segment.GetRawInfo(localIndex);
		IAchievementData achievementData = segment.GenerateData(localIndex);
		if (segment.IsCycle)
		{
			InjectAchievementDataKey(rawInfo.AchievementType, achievementData, rawInfo.GroupParams);
		}
		return new AchievementInfo(rawInfo.Id, segment.StartIndex + localIndex, achievementData, this);
	}

	public void PostParse()
	{

		AchievementKeyCacheDict.Clear();
		BuildGroupSegments();
		if (IsCacheAchievementInfos)
		{
			BuildCachedAchievementInfos();
		}
	}

	public AchievementInfo GenerateAchievementInfo(int groupId, int index)
	{
		if (index < 0 || !GroupToInfosCountDict.TryGetValue(groupId, out var value) || index >= value)
		{
			return AchievementInfo.sEmpty;
		}
		AchievementSegment[] array = GroupSegments[groupId];
		int num = 0;
		int num2 = array.Length - 1;
		while (num < num2)
		{
			int num3 = num + num2 >> 1;
			AchievementSegment achievementSegment = array[num3];
			if (index < achievementSegment.StartIndex + achievementSegment.Count)
			{
				num2 = num3;
			}
			else
			{
				num = num3 + 1;
			}
		}
		AchievementSegment achievementSegment2 = array[num];
		return CreateAchievementInfo(achievementSegment2, index - achievementSegment2.StartIndex);
	}

	public AchievementInfo GetAchievementInfoByGroupAndIndex(int groupId, int index)
	{
		if (IsCacheAchievementInfos)
		{
			if (!AchievementKeyToInfosDict.TryGetValue(groupId, out var value) || index >= value.Length)
			{
				return AchievementInfo.sEmpty;
			}
			return value[index];
		}
		return GenerateAchievementInfo(groupId, index);
	}

	public AchievementInfo GetAchievementInfoById(int id)
	{
		if (IsCacheAchievementInfos)
		{
			AchievementDict.TryGetValue(id, out var value);
			return value;
		}
		var (groupId, index) = AchievementInfo.GetGroupAndIndex(id);
		return GenerateAchievementInfo(groupId, index);
	}

	public IReadOnlyList<AchievementInfo> GetAchievementInfoListByType(AchievementDataKey key)
	{
		if (key == null)
		{
			return null;
		}
		return GetAchievementInfoListByGroupId(GetAchievementKeyToGroup(key));
	}

	public IReadOnlyList<AchievementInfo> GetAchievementInfoListByGroupId(int groupId)
	{
		if (IsCacheAchievementInfos)
		{
			if (!AchievementKeyToInfosDict.TryGetValue(groupId, out var value))
			{
				return null;
			}
			return value;
		}
		if (!GroupToInfosCountDict.TryGetValue(groupId, out var value2))
		{
			return Array.Empty<AchievementInfo>();
		}
		return new AchievementInfoReadOnlyList(this, groupId, value2);
	}

	public AchievementInfo GetAchievementInfoFirstOneByGroupId(int groupId)
	{
		if (IsCacheAchievementInfos)
		{
			IReadOnlyList<AchievementInfo> achievementInfoListByGroupId = GetAchievementInfoListByGroupId(groupId);
			if (achievementInfoListByGroupId.Count <= 0)
			{
				return AchievementInfo.sEmpty;
			}
			return achievementInfoListByGroupId[0];
		}
		return GenerateAchievementInfo(groupId, 0);
	}

	public AchievementInfo GetAchievementInfoFirstOneByKey(AchievementDataKey key)
	{
		if (key == null)
		{
			return AchievementInfo.sEmpty;
		}
		return GetAchievementInfoFirstOneByGroupId(GetAchievementKeyToGroup(key));
	}

	public AchievementInfo GetAchievementInfoLastOneByGroupId(int groupId)
	{
		if (IsCacheAchievementInfos)
		{
			IReadOnlyList<AchievementInfo> achievementInfoListByGroupId = GetAchievementInfoListByGroupId(groupId);
			if (achievementInfoListByGroupId.Count <= 0)
			{
				return AchievementInfo.sEmpty;
			}
			return achievementInfoListByGroupId[achievementInfoListByGroupId.Count - 1];
		}
		if (GroupToInfosCountDict.TryGetValue(groupId, out var value))
		{
			return GenerateAchievementInfo(groupId, value - 1);
		}
		return AchievementInfo.sEmpty;
	}

	public AchievementInfo GetAchievementInfoLastOneByKey(AchievementDataKey key)
	{
		if (key == null)
		{
			return AchievementInfo.sEmpty;
		}
		return GetAchievementInfoLastOneByGroupId(GetAchievementKeyToGroup(key));
	}

	public IEnumerable<AchievementDataKey> GetAchievementDataKeysBySameType(AchievementDataKey key)
	{
		foreach (AchievementDataKey key2 in AchievementKeyToGroupDict.Keys)
		{
			if (key.AchievementType == key2.AchievementType)
			{
				yield return key2;
			}
		}
	}

	public IEnumerable<AchievementDataKey> GetAllAchievementDataKeys()
	{
		return AchievementKeyToGroupDict.Keys;
	}

	public IEnumerable<int> GetAllAchievementDataGroupIds()
	{
		return AchievementGroupToKeyDict.Keys;
	}

	public int GetAchievementKeyToGroup(AchievementDataKey key)
	{
		if (key.Equals(AchievementDataKeyNormal.None))
		{
			return 0;
		}
		if (!AchievementKeyToGroupDict.TryGetValue(key, out var value))
		{
			return -1;
		}
		return value;
	}

	public AchievementDataKey GetAchievementGroupToKey(int groupId)
	{
		if (!AchievementGroupToKeyDict.TryGetValue(groupId, out var value))
		{
			GLoggerErrorInterpolatedStringHandler message = new GLoggerErrorInterpolatedStringHandler(61, 1, out var enabled);
			if (enabled)
			{
				message.AppendLiteral("AchievementRawInfoParser => 分组ID = ");
				message.AppendFormatted(groupId, 0, null, "groupId");
				message.AppendLiteral("，对应的AchievementDataKey不存在！");
			}
			Log.Error(ref message, null, "GetAchievementGroupToKey", "/Volumes/Data/Projects/idleXX_cn_release_android/Shared/GameServer/Common/Parser/Achievement/AchievementInfoParser.cs", 601);
			return AchievementDataKeyNormal.None;
		}
		return value;
	}

	public bool TryGetAchievementGroupToKey(int groupId, out AchievementDataKey result)
	{
		if (!AchievementGroupToKeyDict.TryGetValue(groupId, out result))
		{
			return false;
		}
		return true;
	}

	public bool TryGetGroupIdsByAchievementType(AchievementType type, out List<int> list)
	{
		return AchievementTypeToGroupIdsDict.TryGetValue(type, out list);
	}



}

internal static class JsonUtils
{
    public static string ToJson(object value)=>JsonConvert.SerializeObject(value);
}
internal struct GLoggerErrorInterpolatedStringHandler
{
    private readonly StringBuilder text;
    public GLoggerErrorInterpolatedStringHandler(int literalLength,int formattedCount,out bool enabled)
    {text=new StringBuilder(literalLength);enabled=true;}
    public void AppendLiteral(string value)=>text.Append(value);
    public void AppendFormatted<T>(T value,int alignment,object format,string expression)=>text.Append(value);
    public override string ToString()=>text.ToString();
}
internal sealed class AchievementLogger
{
    private readonly Action<string> report;
    public AchievementLogger(Action<string> report){this.report=report;}
    public void Error(ref GLoggerErrorInterpolatedStringHandler message,object error,string member,string path,int line)
        =>report?.Invoke(message.ToString());
}

}
