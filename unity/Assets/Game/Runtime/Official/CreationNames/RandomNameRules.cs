using System;
using System.Collections.Generic;
using System.Linq;

namespace Zjcs.Official.CreationNames
{
    [Serializable]
    public sealed class RandomNameInfo
    {
        public int Id;
        public int Group;
        public int[] UseTypes;
        public int PosType;
        public string Text;
    }

    public struct RandomNameInfoResult
    {
        public int PrefixId;
        public int InfixId;
        public int SuffixId;
    }

    // Ports RandomNameInfoParser.PostParse and RandomNameDataOfUseType;
    // the host supplies RandomUtils.Range's exclusive-upper-bound transport.
    public sealed class RandomNameRules
    {
        private readonly Dictionary<int, Dictionary<int, Dictionary<int, List<int>>>> data =
            new Dictionary<int, Dictionary<int, Dictionary<int, List<int>>>>();

        public RandomNameRules(IEnumerable<RandomNameInfo> configs)
        {
            foreach (RandomNameInfo info in configs)
                foreach (int useType in info.UseTypes)
                {
                    if (!data.TryGetValue(useType, out var groups))
                        data[useType] = groups = new Dictionary<int, Dictionary<int, List<int>>>();
                    if (!groups.TryGetValue(info.Group, out var positions))
                        groups[info.Group] = positions = new Dictionary<int, List<int>>();
                    if (!positions.TryGetValue(info.PosType, out var ids))
                        positions[info.PosType] = ids = new List<int>();
                    ids.Add(info.Id);
                }
        }

        public bool TryGetRandomName(int useType, Func<int, int, int> range, out RandomNameInfoResult result)
        {
            result = default;
            if (!data.TryGetValue(useType, out var groups)) return false;
            List<int> groupIds = groups.Keys.ToList();
            var prefixWeights = new List<int>();
            int total = 0;
            foreach (int groupId in groupIds)
            {
                int weight = 1;
                foreach (List<int> ids in groups[groupId].Values) weight *= ids.Count;
                total += weight;
                prefixWeights.Add(total);
            }
            int roll = range(0, total);
            int selected = prefixWeights.FindIndex(value => roll < value);
            Dictionary<int, List<int>> positions = groups[groupIds[selected]];
            if (positions.TryGetValue(0, out var values)) result.PrefixId = values[range(0, values.Count)];
            if (positions.TryGetValue(1, out values)) result.InfixId = values[range(0, values.Count)];
            if (positions.TryGetValue(2, out values)) result.SuffixId = values[range(0, values.Count)];
            return true;
        }
    }
}
