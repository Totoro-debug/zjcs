// Selected original current source implementation; explicit configuration and logging boundaries.
using System;
using System.IO;
using System.Linq;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics.CodeAnalysis;
using Zjcs.Official.HomeIncomeRules;
using Zjcs.Official.HomeExperienceRules;
namespace Zjcs.Official.HomeLevelUpRules
{
[Serializable] public sealed class PropCfgInfo
{ public PropType PropType; public bool IsBattleProp; }
public sealed class PropCfgInfoParser
{
    private readonly Dictionary<PropType,PropCfgInfo> configs;
    private bool[] mIsBattlePropTable = Array.Empty<bool>();
    public PropCfgInfoParser(IEnumerable<PropCfgInfo> rows)
    { configs = rows.ToDictionary(row=>row.PropType); BuildIsBattlePropTable(); }
	private void BuildIsBattlePropTable()
	{
		int num = -1;
		foreach (PropType key in configs.Keys)
		{
			if ((int)key > num)
			{
				num = (int)key;
			}
		}
		mIsBattlePropTable = ((num < 0) ? Array.Empty<bool>() : new bool[num + 1]);
		foreach (KeyValuePair<PropType, PropCfgInfo> config in configs)
		{
			mIsBattlePropTable[(int)config.Key] = config.Value.IsBattleProp;
		}
	}
	public bool IsBattleProp(PropType propType)
	{
		if ((uint)propType >= (uint)mIsBattlePropTable.Length)
		{
			return false;
		}
		return mIsBattlePropTable[(int)propType];
	}
}

}
