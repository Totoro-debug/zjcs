// Storage and query boundaries only; all probability and filter execution lives
// in unchanged original methods emitted by the reference preparation script.
public enum ItemType { Money = 1, RandomReward = 110 }
public sealed class ItemInfo { public int ClassId; public ItemType ItemType; }
public sealed class RewardRuleInfo { public List<int> IdList, WeightList; }
public interface IItemFilter { bool CheckValid(ItemInfo item); }
public sealed class ICondition
{
    public sealed class DataHub
    {
        public Zjcs.Official.ItemSources.ItemSourceRewardDataHub Value;
    }
}
public static class Diagnostics
{
    public static void ReportError(string method) { Zjcs.Validation.SourceRewards.Backend.Current.ReportError(method); }
}
public sealed partial class RewardRuleInfoParser
{
    public RewardRuleInfo Get(int id, ICondition.DataHub hub)
    {
        var state = Zjcs.Validation.SourceRewards.Backend.Current;
        state.Query("rule", id, hub.Value);
        return state.RuleMissing ? null : new RewardRuleInfo { IdList=state.Ids, WeightList=state.Weights };
    }
}
public sealed class ItemInfoParser
{
    public ItemInfo Get(int id)
    {
        var state = Zjcs.Validation.SourceRewards.Backend.Current;
        state.Trace.Add("item:"+id);
        return state.MissingItem==id ? null : new ItemInfo { ClassId=id, ItemType=(ItemType)(state.Packages.ContainsKey(id) ? 110 : 1) };
    }
}
public sealed class RandomRewardInfoParser
{
    public MutableWeightRandomSelector<ItemInfo> GetItemListByPackage(int id,ICondition.DataHub hub)
    {
        var state = Zjcs.Validation.SourceRewards.Backend.Current;
        state.Query("package",id,hub.Value);
        var rows=state.Packages[id];
        if(rows==null)return null;
        var result=new MutableWeightRandomSelector<ItemInfo>();
        foreach(var row in rows)result.Add(new ItemInfo {ClassId=row.Item1,ItemType=ItemType.Money},row.Item2);
        return result;
    }
}
public sealed class Parsers
{
    public static readonly Parsers Instance=new Parsers();
    public readonly ItemInfoParser ItemInfoParser=new ItemInfoParser();
    public readonly RandomRewardInfoParser RandomRewardInfoParser=new RandomRewardInfoParser();
}
