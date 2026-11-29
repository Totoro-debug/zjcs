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
    /*RECORD_METHODS*/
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
    /*GET_GROUP*/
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
        /*ORACLE_OWNER*/
    }
    /*PLAYER_METHODS*/
    /*RESPONSE_METHOD*/
}
}
