using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using Newtonsoft.Json;

namespace Zjcs.Official.AchievementRules
{
/*SOURCE_TYPES*/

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
    /*KEY_EQUALITY*/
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
    /*LOGGER_FIELD*/
    public AchievementRawInfoParser(IEnumerable<AchievementRawInfo> rows,
        Func<AchievementType,string,IAchievementData> readData,
        Func<AchievementType,string,AchievementDataKey> createKey,Action<string> reportError=null)
    {
        configs=(rows??throw new ArgumentNullException(nameof(rows))).ToDictionary(row=>row.Id);
        this.readData=readData??throw new ArgumentNullException(nameof(readData));
        this.createKey=createKey??throw new ArgumentNullException(nameof(createKey));
        Log=new AchievementLogger(reportError);
        /*ORACLE_OWNER*/
        PostParse();
    }
    public AchievementRawInfo Get(int id)=>configs.TryGetValue(id,out var row)?row:null;
    /*PARSER*/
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
/*ORACLE_PORTS*/
}
