using System;
using System.Collections.Generic;

namespace Zjcs.Official.Cooking
{
    // Original method bodies; the owning player/parser supply their actual data.
    public static class OfficialCookingQueries
    {
        public static bool IsConditionMet(string type, int map, int item, int source,
            Func<int, bool> mapAccessible, Func<int, int, bool> itemUsed)
        {
            switch (type) {
                case "NoneCondition": return true;
                case "AlwaysCondition": return false;
                case "MapUnlockCondition": return mapAccessible(map);
                case "UsedItemCondition": return itemUsed(item, source);
                default: throw new InvalidOperationException("Bind the original cooking condition: " + type);
            }
        }
public static long CalcCanMakeCount(IEnumerable<KeyValuePair<int, long>> Materials, long maximum, Func<int, long> amount)
	{
		if (Materials == null)
		{
			return 0L;
		}
		long num = maximum;
		foreach (KeyValuePair<int, long> material in Materials)
		{
			long itemAmount = amount(material.Key);
			num = Math.Min(num, itemAmount / material.Value);
		}
		return num;
	}

public static float GetTotalCurePercent(float CurePercent, double CureValue, double maxHp)
	{
		float num = CurePercent;
		if (CureValue > 0.0)
		{
			num += (float)(CureValue / maxHp);
		}
		return num;
	}

public static long GetTotalCureValue(float CurePercent, double CureValue, double maxHp)
	{
		return (long)(CureValue + maxHp * (double)CurePercent);
	}

public static int GetBestUnlockedRecoveryCookingId<T>(IEnumerable<T> recoveryRecipes,
        Func<T, bool> limited, Func<T, float> recovery, Func<T, int> itemId, Action<string> report)
    {
        if (recoveryRecipes == null) {
            report("CookingInfoParser GetBestUnlockedRecoveryCookingId error: cant find any cooking, type:Recovery");
            return 0;
        }
		float num = float.MinValue;
		int result = 0;
		foreach (T item in recoveryRecipes)
		{
			if (!limited(item))
			{
				float totalCurePercent = recovery(item);
				if (totalCurePercent >= num)
				{
					result = itemId(item);
					num = totalCurePercent;
				}
			}
		}
		return result;
	}

public static void GetUnlockedCooking<T>(IEnumerable<T> recipes, Func<T, bool> limited, ref List<T> cookingInfos)
	{
		cookingInfos.Clear();
		foreach (T value in recipes)
		{
			if (!limited(value))
			{
				cookingInfos.Add(value);
			}
		}
	}

public static int GetLearnedCount<T>(IEnumerable<T> recipes, Func<T, bool> limited)
	{
		int num = 0;
		foreach (T value in recipes)
		{
			if (!limited(value))
			{
				num++;
			}
		}
		return num;
	}

public static int Float2Int(float val)
	{
		return (int)((double)val * 10000.0);
	}
    }
}
