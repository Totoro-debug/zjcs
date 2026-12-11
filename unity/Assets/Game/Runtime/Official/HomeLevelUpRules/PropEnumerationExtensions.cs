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

public static class PropEnumerationExtensions
{
	public static void VisitProps<TVisitor>(this IReadOnlyDictionary<PropType, long> source, ref TVisitor visitor) where TVisitor : struct, IPropVisitor
	{
		if (source == null)
		{

			HomeLevelUpDiagnostics.Error("BattleFormulaHandler original input error");
			throw new ArgumentNullException("source");
		}
		if (source is PropDictionaryForCustom propDictionaryForCustom)
		{
			{
				foreach (KeyValuePair<PropType, long> item in propDictionaryForCustom)
				{
					visitor.Visit(item.Key, item.Value);
				}
				return;
			}
		}
		if (source is Dictionary<PropType, long> dictionary)
		{
			{
				foreach (KeyValuePair<PropType, long> item2 in dictionary)
				{
					visitor.Visit(item2.Key, item2.Value);
				}
				return;
			}
		}
		foreach (KeyValuePair<PropType, long> item3 in source)
		{
			visitor.Visit(item3.Key, item3.Value);
		}
	}
}

}
