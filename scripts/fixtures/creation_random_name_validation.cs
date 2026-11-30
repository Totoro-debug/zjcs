using System;
using System.Collections.Generic;
using System.Linq;
using Zjcs.Official.CreationNames;

public static class CreationRandomNameValidation
{
    public static void Run(RandomNameInfo[] officialRows)
    {
        var rows = new[] {
            new RandomNameInfo { Id=1, Group=9, UseTypes=new[]{0}, PosType=0 },
            new RandomNameInfo { Id=2, Group=9, UseTypes=new[]{0}, PosType=0 },
            new RandomNameInfo { Id=3, Group=9, UseTypes=new[]{0}, PosType=2 },
            new RandomNameInfo { Id=4, Group=4, UseTypes=new[]{0}, PosType=0 },
            new RandomNameInfo { Id=5, Group=4, UseTypes=new[]{0}, PosType=1 },
            new RandomNameInfo { Id=6, Group=4, UseTypes=new[]{0}, PosType=1 },
            new RandomNameInfo { Id=7, Group=4, UseTypes=new[]{0}, PosType=2 },
            new RandomNameInfo { Id=8, Group=1, UseTypes=new[]{1}, PosType=2 },
        };
        var rules = new RandomNameRules(rows);
        var draws = new Queue<int>(new[]{2,0,1,0});
        var upperBounds = new List<int>();
        RandomNameInfoResult result;
        Require(rules.TryGetRandomName(0, (min,max)=>{upperBounds.Add(max);return draws.Dequeue();}, out result));
        Require(result.PrefixId==4 && result.InfixId==6 && result.SuffixId==7 && draws.Count==0);
        Require(upperBounds.SequenceEqual(new[]{4,1,2,1}));
        Require(rules.TryGetRandomName(0, (min,max)=>max-1, out result) && result.InfixId==6);
        Require(rules.TryGetRandomName(0, (min,max)=>0, out result)
            && result.PrefixId==1 && result.InfixId==0 && result.SuffixId==3);
        Require(rules.TryGetRandomName(1, (min,max)=>0, out result)
            && result.PrefixId==0 && result.InfixId==0 && result.SuffixId==8);
        Require(!rules.TryGetRandomName(99, (min,max)=>{throw new Exception("Unexpected random draw");}, out result));

        var actual = new RandomNameRules(officialRows);
        var byId = officialRows.ToDictionary(row=>row.Id);
        var random = new Random(911156995);
        foreach(int sex in new[]{0,1,2})
            for(int i=0;i<1000;i++)
            {
                Require(actual.TryGetRandomName(sex, random.Next, out result));
                var selected = new[]{result.PrefixId,result.InfixId,result.SuffixId}
                    .Where(id=>id!=0).Select(id=>byId[id]).ToArray();
                Require(selected.Length>0 && selected.Select(row=>row.Group).Distinct().Count()==1);
                Require(selected.All(row=>row.UseTypes.Contains(sex) && !string.IsNullOrEmpty(row.Text)));
            }
    }

    private static void Require(bool value) { if(!value) throw new Exception("Original random-name rule validation failed"); }
}
