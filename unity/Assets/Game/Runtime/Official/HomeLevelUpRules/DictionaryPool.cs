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

public static class DictionaryPool<K, V>
{
	[ThreadStatic]
	private static Stack<Dictionary<K, V>> sPool;

	public static Dictionary<K, V> Rent()
	{
		Dictionary<K, V> result = default;
		if (sPool != null && sPool.TryPop(out result))
		{
			return result;
		}
		return new Dictionary<K, V>();
	}

	public static void Return(Dictionary<K, V> list)
	{
		list.Clear();
		if (sPool == null)
		{
			sPool = new Stack<Dictionary<K, V>>();
		}
		sPool.Push(list);
	}
}

}
