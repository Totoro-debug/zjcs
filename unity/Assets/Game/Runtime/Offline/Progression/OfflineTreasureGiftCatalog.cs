using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.Linq;
using Newtonsoft.Json;
using UnityEngine;
using A=Zjcs.Official.AchievementRules;

namespace Zjcs.Offline.Progression
{
    public sealed class TreasureGiftEntry
    {
        public readonly int Id,Group,Index,Type,TemplateId;
        public readonly long Target;
        public readonly IReadOnlyDictionary<int,long> Rewards;
        internal TreasureGiftEntry(A.AchievementInfo info,long target)
        {
            Id=info.Id;Group=info.Group;Index=info.Index;Type=(int)info.AchievementType;TemplateId=info.RawId;Target=target;
            Rewards=new ReadOnlyDictionary<int,long>(info.Reward==null?new Dictionary<int,long>():new Dictionary<int,long>(info.Reward));
        }
    }

    // The same original segment index supplies both gift tabs. Counts, inventory,
    // claims and notifications belong to the role service, not this configuration.
    public sealed class OfflineTreasureGiftCatalog
    {
        private sealed class Payload { public A.AchievementRawInfo[] Rows; }
        private readonly A.AchievementRawInfoParser index;
        public static OfflineTreasureGiftCatalog LoadDefault()
        {
            var asset=Resources.Load<TextAsset>("Treasure/treasure-gifts");
            if(!asset)throw new InvalidOperationException("Original treasure gift configuration is missing.");
            return FromJson(asset.text);
        }
        public static OfflineTreasureGiftCatalog FromJson(string json)
        {
            var rows=JsonConvert.DeserializeObject<Payload>(json)?.Rows;
            if(rows==null||rows.Length==0||rows.Any(row=>row==null||row.Id<=0||row.Group<=0||row.Group>4095||
                (int)row.AchievementType!=15&&(int)row.AchievementType!=71||!string.IsNullOrEmpty(row.GroupParams)))
                throw new FormatException("Original treasure gift configuration is invalid.");
            return new OfflineTreasureGiftCatalog(rows);
        }
        private OfflineTreasureGiftCatalog(A.AchievementRawInfo[] rows)
        {
            index=new A.AchievementRawInfoParser(rows,ReadData,CreateKey,Debug.LogError);
            // The two selected count tasks have monotonic targets. Verify the
            // original segment edges and each repeated increment before using
            // a logarithmic lookup over their large, lazily generated groups.
            foreach (var group in index.GroupSegments) {
                long previous = -1;
                foreach (var segment in group.Value) {
                    if (segment.IsCycle && segment.Datas.Any(data => Target(data) < 0))
                        throw new FormatException("Treasure gift increments must be nonnegative.");
                    int inspected = segment.IsCycle ? Math.Min(segment.Count, segment.RawInfos.Count + 1) : segment.Count;
                    for (int local = 0; local < inspected; local++) {
                        long target = Get(group.Key, segment.StartIndex + local).Target;
                        if (target < previous) throw new FormatException("Treasure gift targets are not monotonic.");
                        previous = target;
                    }
                    long end = Get(group.Key, segment.StartIndex + segment.Count - 1).Target;
                    if (end < previous) throw new FormatException("Treasure gift target overflow.");
                    previous = end;
                }
            }
        }
        private static long Target(A.IAchievementData data) => data is A.AchievementDataTreasureStarCount star ? star.Count
            : data is A.AchievementDataTreasureTimeSandCostItem sands ? sands.Count
            : throw new FormatException("Unknown treasure gift progress data.");
        private static A.AchievementDataKey CreateKey(A.AchievementType type,string parameters)
        {
            if(!string.IsNullOrEmpty(parameters))throw new NotSupportedException("Bind the original parameterized treasure achievement key.");
            return new A.AchievementDataKeyNormal(type);
        }
        private static A.IAchievementData ReadData(A.AchievementType type,string json)
        {
            switch((int)type)
            {
                case 15:return JsonConvert.DeserializeObject<A.AchievementDataTreasureStarCount>(json);
                case 71:return JsonConvert.DeserializeObject<A.AchievementDataTreasureTimeSandCostItem>(json);
                default:throw new NotSupportedException("Bind the original treasure achievement data type.");
            }
        }
        public IReadOnlyList<int> Groups(int type)=>index.TryGetGroupIdsByAchievementType((A.AchievementType)type,out var groups)
            ?Array.AsReadOnly(groups.ToArray()):Array.Empty<int>();
        public int Count(int group)=>index.GroupToInfosCountDict.TryGetValue(group,out int count)?count:0;
        public int Type(int group) => index.TryGetAchievementGroupToKey(group, out var key) ? (int)key.AchievementType : 0;
        public int MaximumCompletedIndex(int group, long progress)
        {
            int low = 0, high = Count(group);
            while (low < high) {
                int middle = low + (high - low) / 2;
                if (Get(group, middle).Target <= progress) low = middle + 1;
                else high = middle;
            }
            return low - 1;
        }
        public TreasureGiftEntry Get(int group,int position)
        {
            if(position<0||position>=Count(group))return null;
            var info=index.GetAchievementInfoByGroupAndIndex(group,position);
            long target=info.AchievementData is A.AchievementDataTreasureStarCount star?star.Count:
                ((A.AchievementDataTreasureTimeSandCostItem)info.AchievementData).Count;
            return new TreasureGiftEntry(info,target);
        }
    }
}
