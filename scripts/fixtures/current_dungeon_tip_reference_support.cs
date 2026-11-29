// Test boundaries for compiling the verified, unmodified current client nodes.
// The predicates and event handlers under comparison come from official inputs.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using Common;

[AttributeUsage(AttributeTargets.Class)] public sealed class MenuPathAttribute:Attribute { public MenuPathAttribute(string value){} }
public interface IEnterNewDay{}
public sealed class ReferenceDay:IEnterNewDay{}
public interface INodeInstanceInfo{}
public sealed class DailyDungeonInstanceInfo:INodeInstanceInfo
{ public int DungeonBattleId;public DailyDungeonDifficulty? DailyDungeonDifficulty;public bool IsOnlyShowLastDailyDungeon=true; }
public struct ReferenceTipState{public string Data;}
public abstract class TipDotNodeBase
{
    public INodeInstanceInfo Instance;public int Dirty;public ReferenceTipState TipDotInfo;
    public virtual void Init(){}public virtual void Release(){}public abstract TipDotNodeBase Clone();
    protected T GetInstanceInfo<T>()=>Instance is T value?value:default;
    public void SetDirty()=>Dirty++;
}
public abstract class TipDotConditionNodeBase:TipDotNodeBase {public abstract bool CheckShowTip();}
public abstract class TipDotAchievementConditionNode:TipDotConditionNodeBase
{
    public List<AchievementTypeAndParamItem> AchievementTypeAndParamList;
    public virtual void Fill(TipDotNodeBase source){}
}
public static class MeManager{public static Player MainPlayer;}
public static class Parsers{public static readonly ReferenceParsers Instance=new ReferenceParsers();}
public sealed class ReferenceParsers
{
    public readonly DailyDungeonBattleInfoParser DailyDungeonBattleInfoParser=new DailyDungeonBattleInfoParser();
    public readonly ReferenceFunctionLimitParser FunctionLimitInfoParser=new ReferenceFunctionLimitParser();
}
public sealed class ReferenceFunctionLimitParser{public bool IsLimit(Player player,FunctionType function){ReferenceTipInput.Calls.Add("limit:"+(int)function);return ReferenceTipInput.Limited;}}
public static class ReferenceTipInput
{
    public static bool HasInfo=true,Limited=true,Unlocked=true,Visible=true,Personal,Top,Feature=true,InMatch,DailyMatch,MaximumMatch;
    public static int Remain=2,Errors;public static List<int> Possible=new List<int>();
    public static Dictionary<int,PlayerUnlockedDifficultyDictSubValueWrap> UnlockedByDungeon=new Dictionary<int,PlayerUnlockedDifficultyDictSubValueWrap>();
    public static Dictionary<int,int> EntryMaps=new Dictionary<int,int>();
    public static readonly ReferenceDaySubscriber Day=new ReferenceDaySubscriber();
    public static readonly List<string> Calls=new List<string>();
    public static void Reset()
    {
        HasInfo=Limited=Unlocked=Visible=Feature=true;Personal=Top=InMatch=DailyMatch=MaximumMatch=false;Remain=2;Errors=0;Possible.Clear();UnlockedByDungeon.Clear();EntryMaps.Clear();Day.Handlers.Clear();Calls.Clear();
        UnlockedByDungeon.Add(11,new PlayerUnlockedDifficultyDictSubValueWrap());EntryMaps.Add(11,13);MeManager.MainPlayer=new Player();
    }
}
public sealed class ReferenceDaySubscriber:MessagePipe.ISubscriber<IEnterNewDay>
{
    public readonly List<Action<IEnterNewDay>> Handlers=new List<Action<IEnterNewDay>>();
    public IDisposable Subscribe(Action<IEnterNewDay> callback){Handlers.Add(callback);return new ReferenceLease(()=>Handlers.Remove(callback));}
    public void Emit(){foreach(var callback in Handlers.ToArray())callback(new ReferenceDay());}
}
public sealed class ReferenceLease:IDisposable{Action release;public ReferenceLease(Action value)=>release=value;public void Dispose(){release?.Invoke();release=null;}}
public sealed class ReferenceDailyDungeonData{public Dictionary<int,PlayerUnlockedDifficultyDictSubValueWrap> UnlockedDifficultyDict=>ReferenceTipInput.UnlockedByDungeon;}
public sealed class Player
{
    public event Action<int,int,MapRegionStatus,MapRegionStatus> OnMapStatusUpdate;
    public event Action<long,long> OnCombatRatingChanged;
    public event Action<int,DailyDungeonDifficulty,BattleResultGradeType> OnDailyDungeonBestGradeUpdate;
    public event Action<int,DailyDungeonDifficulty> OnDailyDungeonUnlockedDifficultyUpdate;
    public event Action<int> OnUpdateDailyDungeonRemainCount;
    public event Action OnGameMatchUpdate;
    public bool IsUnlockDailyDungeonByInfo(DailyDungeonBattleInfo info){ReferenceTipInput.Calls.Add("unlock:"+info.DungeonBattleId);return ReferenceTipInput.Unlocked;}
    public bool IsAnyCanGetAchievementReward(AchievementDataKeyDailyDungeonPersonalGrade key){ReferenceTipInput.Calls.Add("personal:"+key.Id+":"+(int)key.Difficulty);return ReferenceTipInput.Personal;}
    public bool IsAnyCanGetAchievementReward(AchievementDataKeyDailyDungeonGradeTop key)
    {if(key.Range!=TopRangeType.Domain)throw new InvalidOperationException("Reference top range changed");ReferenceTipInput.Calls.Add("top:"+key.Id+":"+(int)key.Difficulty);return ReferenceTipInput.Top;}
    public PlayerUnlockedDifficultyDictSubValueWrap GetUnlockedDailyDungeonDifficulties(int id){ReferenceTipInput.Calls.Add("unlocked:"+id);return ReferenceTipInput.UnlockedByDungeon.TryGetValue(id,out var value)?value:null;}
    public bool CanUnlockDailyDungeonDifficulty(DailyDungeonBattleInfo info,DailyDungeonDifficulty difficulty){ReferenceTipInput.Calls.Add("can:"+info.DungeonBattleId+":"+(int)difficulty);return ReferenceTipInput.Possible.Contains((int)difficulty);}
    public bool IsUnlockDailyDungeon()=>ReferenceTipInput.Feature;
    public ReferenceDailyDungeonData DailyDungeonData{get;}=new ReferenceDailyDungeonData();
    public int GetDailyDungeonRemainCount()=>ReferenceTipInput.Remain;
    public bool IsInGameMatch=>ReferenceTipInput.InMatch;
    public ReferenceGameMatchInfo GameMatchInfo=>new ReferenceGameMatchInfo{MatchTarget=ReferenceTipInput.DailyMatch?new TeamTargetDailyDungeon{DungeonBattleId=11,Difficulty=DailyDungeonDifficulty.Hard}:new object()};
    public void EmitMap()=>OnMapStatusUpdate?.Invoke(13,1,MapRegionStatus.Private,MapRegionStatus.Public);
    public void EmitRating(long before,long after)=>OnCombatRatingChanged?.Invoke(before,after);
    public void EmitBest()=>OnDailyDungeonBestGradeUpdate?.Invoke(99,DailyDungeonDifficulty.Hell,BattleResultGradeType.S);
    public void EmitUnlock(int id)=>OnDailyDungeonUnlockedDifficultyUpdate?.Invoke(id,DailyDungeonDifficulty.Hard);
    public void EmitRemain()=>OnUpdateDailyDungeonRemainCount?.Invoke(ReferenceTipInput.Remain);
    public void EmitMatch()=>OnGameMatchUpdate?.Invoke();
    public int Subscribers=>(OnMapStatusUpdate?.GetInvocationList().Length??0)+(OnCombatRatingChanged?.GetInvocationList().Length??0)+(OnDailyDungeonBestGradeUpdate?.GetInvocationList().Length??0)
        +(OnDailyDungeonUnlockedDifficultyUpdate?.GetInvocationList().Length??0)+(OnUpdateDailyDungeonRemainCount?.GetInvocationList().Length??0)+(OnGameMatchUpdate?.GetInvocationList().Length??0);
}
public sealed class ReferenceGameMatchInfo{public object MatchTarget;}
public sealed class TeamTargetDailyDungeon{public int DungeonBattleId;public DailyDungeonDifficulty Difficulty;}
public static class DailyDungeonUtils
{
    public static bool IsShowDifficulty(int id,DailyDungeonDifficulty difficulty){ReferenceTipInput.Calls.Add("visible:"+id+":"+(int)difficulty);return ReferenceTipInput.Visible;}
    public static bool IsMaxDifficultyDungeon(int id,DailyDungeonDifficulty difficulty)=>ReferenceTipInput.MaximumMatch;
}
public static class MapUtils
{
    public static int MapCompareToAndReturnOrder(int current,int currentOrder,int target,out int targetOrder)
    {targetOrder=target;return currentOrder.CompareTo(targetOrder);}
}
namespace Common
{
    public sealed class DailyDungeonBattleInfo{public int DungeonBattleId,EntryMapClassId;}
    public sealed class DailyDungeonBattleInfoParser
    {
        public DailyDungeonBattleInfo Get(int id)=>ReferenceTipInput.HasInfo?new DailyDungeonBattleInfo{DungeonBattleId=id,EntryMapClassId=ReferenceTipInput.EntryMaps.TryGetValue(id,out var map)?map:13}:null;
    }
    public sealed class PlayerUnlockedDifficultyDictSubValueWrap:List<DailyDungeonDifficulty>{}
    public sealed class AchievementTypeAndParamItem:ICloneable
    {public int AchievementType;public string JsonParam;public object Clone()=>new AchievementTypeAndParamItem{AchievementType=AchievementType,JsonParam=JsonParam};}
    public sealed class AchievementDataKeyDailyDungeonPersonalGrade{public readonly int Id;public readonly DailyDungeonDifficulty Difficulty;public AchievementDataKeyDailyDungeonPersonalGrade(int id,DailyDungeonDifficulty difficulty){Id=id;Difficulty=difficulty;}}
    public sealed class AchievementDataKeyDailyDungeonGradeTop{public readonly int Id;public readonly DailyDungeonDifficulty Difficulty;public readonly TopRangeType Range;public AchievementDataKeyDailyDungeonGradeTop(int id,DailyDungeonDifficulty difficulty,TopRangeType range){Id=id;Difficulty=difficulty;Range=range;}}
}
namespace GFrameCore.Extensions.Cloneable
{
    public interface IFillable<T>{void Fill(T source);}
    public static class CloneableHelper{public static void ThrowException(bool missing,string name)=>throw new ArgumentException(name);}
    public sealed class ClonerResolver
    {
        public static readonly ClonerResolver Instance=new ClonerResolver();public ReferenceCloner<T> GetClonerWithVerify<T>()=>new ReferenceCloner<T>();
    }
    public sealed class ReferenceCloner<T>
    {
        public void Fill(ref T target,T source)
        {
            if(source==null){target=default;return;}var result=(IList)Activator.CreateInstance(source.GetType());
            foreach(var value in (IEnumerable)source)result.Add(value is ICloneable cloneable?cloneable.Clone():value);target=(T)(object)result;
        }
    }
}
namespace Framework.DependencyInjection{public sealed class InjectAttribute:Attribute{}}
namespace Framework.Logging.InterpolatedStringHandler
{
    public struct GLoggerErrorInterpolatedStringHandler
    {
        public GLoggerErrorInterpolatedStringHandler(int length,int count,out bool enabled){enabled=false;}
        public void AppendLiteral(string value){}public void AppendFormatted<T>(T value,int alignment,string format,string expression){}
    }
}
namespace Framework.Logging
{
    public static class Log{public static void Error(ref InterpolatedStringHandler.GLoggerErrorInterpolatedStringHandler message,object context,string method,string file,int line)=>ReferenceTipInput.Errors++;}
}
namespace MessagePipe
{
    public interface ISubscriber<T>{IDisposable Subscribe(Action<T> callback);}
    public abstract class MessageHandlerFilter<T>{}
    public static class SubscriberExtensions{public static IDisposable Subscribe<T>(ISubscriber<T> subscriber,Action<T> callback,MessageHandlerFilter<T>[] filters)=>subscriber.Subscribe(callback);}
}
namespace R3
{
    public struct DisposableBag:IDisposable
    {internal List<IDisposable> Items;public void Dispose(){if(Items!=null)foreach(var item in Items)item.Dispose();Items=null;}}
    public static class Disposable{public static void AddTo<T>(T value,ref DisposableBag bag)where T:IDisposable{if(bag.Items==null)bag.Items=new List<IDisposable>();bag.Items.Add(value);}}
}
