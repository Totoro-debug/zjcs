using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Official.ItemSources;
using Original=ItemSourceRewardOriginal;

namespace Zjcs.Validation.SourceRewards
{
    public sealed class Backend : IItemSourceRewardTables
    {
        public static Backend Current;
        public readonly List<string> Trace=new List<string>();
        public List<int> Ids=new List<int>(), Weights=new List<int>();
        public readonly Dictionary<int,List<Tuple<int,int>>> Packages=new Dictionary<int,List<Tuple<int,int>>>();
        public bool RuleMissing;
        public int MissingItem=-1;
        public ItemSourceRewardDataHub ExpectedHub;
        public void Query(string kind,int id,ItemSourceRewardDataHub hub)
        {
            if(!ReferenceEquals(ExpectedHub,hub))throw new InvalidOperationException("Original data hub lost.");
            Trace.Add(kind+":"+id+":"+hub.Values[ItemSourceConditionDataType.PlayerLevel]+":"+hub.Values[ItemSourceConditionDataType.PlayerMapClassId]);
        }
        public ItemSourceRewardRule Get(int id,ItemSourceRewardDataHub hub)
        {
            Query("rule",id,hub);
            return RuleMissing ? null : new ItemSourceRewardRule { IdList=Ids,WeightList=Weights };
        }
        public ItemSourceRewardItem GetItem(int id)
        {
            Trace.Add("item:"+id);
            return MissingItem==id ? null : new ItemSourceRewardItem {ClassId=id,ItemType=Packages.ContainsKey(id) ? 110 : 1};
        }
        public ItemSourceRewardSelector<ItemSourceRewardItem> GetItemListByPackage(int id,ItemSourceRewardDataHub hub)
        {
            Query("package",id,hub);
            var rows=Packages[id];
            if(rows==null)return null;
            var selector=new ItemSourceRewardSelector<ItemSourceRewardItem>(ReportError);
            foreach(var row in rows)selector.Add(new ItemSourceRewardItem {ClassId=row.Item1,ItemType=1},row.Item2);
            return selector;
        }
        public void ReportError(string method) {Trace.Add("error:"+method);}
    }

    public static class ItemSourceRewardProbabilitiesValidation
    {
        static int checks,cases;
        static readonly int[] Boundary={int.MinValue,-100,-1,0,1,2,3,17,100,16777217,int.MaxValue};
        sealed class Player : IItemSourcePlayer
        {
            public bool HasItem(int id,long count)=>false;
            public bool RegionIsActived(int map,int region)=>false;
            public bool IsArenaFunctionLimited=>false;
            public int ArenaAwardSeasonId=>0;
        }
        sealed class Filter : IItemSourceRewardFilter,Original.IItemFilter
        {
            readonly Backend state;readonly int kind;
            public Filter(Backend state,int kind){this.state=state;this.kind=kind;}
            bool Valid(int id)
            {
                state.Trace.Add("filter:"+kind+":"+id);
                if(kind==3&&id==2)throw new ArgumentException("Original filter failure.");
                return kind==0 ? id%2==0 : kind==1 ? id!=4 : true;
            }
            public bool CheckValid(ItemSourceRewardItem item)=>Valid(item.ClassId);
            public bool CheckValid(Original.ItemInfo item)=>Valid(item.ClassId);
        }
        static void Need(bool condition,string text)
        {
            checks++;if(!condition)throw new InvalidOperationException(text);
        }
        static string Read(Func<List<(int,double)>> action)
        {
            try{return string.Join(";",action().Select(row=>row.Item1+":"+BitConverter.DoubleToInt64Bits(row.Item2)));}
            catch(Exception exception){return "exception:"+exception.GetType().FullName;}
        }
        static string Compare(Backend state,int[] filters=null)
        {
            cases++;
            var hub=new ItemSourceRewardDataHub(new Player());
            hub.Supply(ItemSourceConditionDataType.PlayerLevel,167);
            hub.Supply(ItemSourceConditionDataType.PlayerSubRank,8);
            hub.Supply(ItemSourceConditionDataType.PlayerMapClassId,13);
            state.ExpectedHub=hub;Backend.Current=state;
            var actualFilters=filters?.Select(id=>(IItemSourceRewardFilter)new Filter(state,id)).ToList();
            string actual=Read(()=>new ItemSourceRewardProbabilities(state).GetRewardItemsAndProbabilities(99,hub,actualFilters));
            string trace=string.Join("|",state.Trace);state.Trace.Clear();
            var originalFilters=filters?.Select(id=>(Original.IItemFilter)new Filter(state,id)).ToList();
            string expected=Read(()=>new Original.RewardRuleInfoParser().GetRewardItemsAndProbabilities(99,new Original.ICondition.DataHub {Value=hub},originalFilters));
            Need(actual==expected,"Probability/exception differs at case "+cases+": "+actual+" / "+expected);
            Need(trace==string.Join("|",state.Trace),"Query/filter order differs at case "+cases+": "+trace+" / "+string.Join("|",state.Trace));
            return actual;
        }
        static Backend One(int weight=100,params Tuple<int,int>[] contents)
        {
            var state=new Backend {Ids=new List<int>{100},Weights=new List<int>{weight}};
            state.Packages.Add(100,contents.ToList());return state;
        }
        static Tuple<int,int> Row(int id,int weight)=>Tuple.Create(id,weight);

        public static void Run()
        {
            try
            {
                Need(Compare(One(1,Row(1,1),Row(2,1)))=="1:0;2:0","Original fractional truncation must remain visible.");
                var reverse=One(100,Row(1,1),Row(2,2),Row(3,3),Row(4,4));
                Compare(reverse,new[]{0,1});
                Need(string.Join("|",reverse.Trace).Contains("filter:0:4|filter:1:4|filter:0:3|filter:0:2|filter:1:2|filter:0:1"),"Original reverse traversal and filter short circuit.");
                var direct=new Backend {Ids=new List<int>{1,1,4},Weights=new List<int>{10,20,30}};
                Compare(direct,new[]{0});Need(!direct.Trace.Any(row=>row.StartsWith("filter:")),"Original direct rewards bypass this filter helper.");
                Compare(One(100),new[]{0});
                var missing=One();missing.Packages[100]=null;Compare(missing);
                Compare(new Backend {RuleMissing=true});
                Compare(new Backend {Ids=new List<int>{1},MissingItem=1});
                Compare(new Backend {Ids=new List<int>{1},Weights=new List<int>()});
                Compare(One(100,Row(1,1),Row(2,1)),new[]{3});
                foreach(int left in Boundary)foreach(int right in Boundary)foreach(int total in Boundary)
                    Compare(One(total,Row(1,left),Row(2,right)));
                var random=new System.Random(180719);
                for(int n=0;n<1200;n++)
                {
                    var state=new Backend();
                    for(int package=100;package<103;package++)
                    {
                        var rows=new List<Tuple<int,int>>();
                        for(int k=random.Next(7);k>0;k--)rows.Add(Row(random.Next(1,7),random.Next(5)==0 ? Boundary[random.Next(Boundary.Length)] : random.Next(-5,500)));
                        state.Packages.Add(package,rows);
                    }
                    for(int k=random.Next(9);k>0;k--){state.Ids.Add(random.Next(2)==0 ? random.Next(100,103) : random.Next(1,7));state.Weights.Add(random.Next(5)==0 ? Boundary[random.Next(Boundary.Length)] : random.Next(-3,150));}
                    Compare(state,n%4==0 ? null : n%4==1 ? Array.Empty<int>() : n%4==2 ? new[]{0,1} : new[]{3});
                }
                string work=Environment.GetEnvironmentVariable("ZJCS_SOURCE_REWARD_OUTPUT");
                File.WriteAllText(Path.Combine(work,"reward-probabilities-result.json"),"{\"passed\":true,\"checks\":"+checks+",\"cases\":"+cases+"}");
                Debug.Log("SOURCE_REWARD_PROBABILITIES_PASSED: "+checks+" / "+cases);EditorApplication.Exit(0);
            }
            catch(Exception exception){Debug.LogException(exception);EditorApplication.Exit(1);}
        }
    }
}
