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
[Serializable] public sealed class RolePropGroupInfo
{
    public int ID, LevelPropID, ExtraLevelPropID;
    public SubRank SubRank;
    internal HomeCharacterBattleTables Tables;
	public Dictionary<PropType, long> GetProps(int level)
	{
		Dictionary<PropType, long> result = new Dictionary<PropType, long>();
		GetProps(level, result);
		return result;
	}
	public void GetProps(int level, Dictionary<PropType, long> result)
	{
		LevelPropParser levelPropParser = Tables.LevelPropParser;
		IReadOnlyDictionary<PropType, long> props = levelPropParser.GetProps(LevelPropID, level);
		Tables.Formula.MergePropsInPlace(result, props);
		if (ExtraLevelPropID != 0)
		{
			IReadOnlyDictionary<PropType, long> props2 = levelPropParser.GetProps(ExtraLevelPropID, level);
			Tables.Formula.MergePropsInPlace(result, props2);
		}
	}
}

}
