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
        }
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
