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

public static class PropDictionaryUtils
{
	public const int kDefaultToNullValue = 0;

	private static bool EnableMemoryOptimization => true;

	public static bool IsValueInIntRange(long value)
	{
		if (value <= int.MaxValue)
		{
			return value >= int.MinValue;
		}
		return false;
	}

	public static IPropDictionary Create()
	{
		if (EnableMemoryOptimization)
		{
			return new PropDictionaryForCustom();
		}
		return new PropDictionaryForNormal();
	}
}

}
