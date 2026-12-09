using System;
using System.Collections.Generic;

namespace Zjcs.Official.Cooking
{
    [Serializable] public sealed class CookingEffectTier
    {
        public int CookingId, Efficiency;
        public long StartCount, EndCount;
        public bool HasEnd => EndCount > 0;
public long GetEffectCount(long count)
	{
		if (HasEnd && count > EndCount)
		{
			return EndCount - StartCount + 1;
		}
		if (count < StartCount)
		{
			return 0L;
		}
		return count - StartCount + 1;
	}
public bool InRange(long count)
	{
		if (count < StartCount)
		{
			return false;
		}
		if (!HasEnd)
		{
			return true;
		}
		return count <= EndCount;
	}
    }
    [Serializable] public sealed class CookingPermanentEffect
    {
        public int PropId;
        public List<int> PropTypes;
    }
    [Serializable] public sealed class CookingPermanentRecipe
    {
        public int Id, Rank;
        public CookingPermanentEffect Effect;
    }
    [Serializable] public sealed class CookingDescriptionStatus
    {
        public int ClassId, MaxActivateTimes, ActivateModeType;
        public bool IsReduceOncePerPlay;
        public List<int> Scopes, FightStatusIds;
public List<int> GetVaildShowScopes(Func<int, bool> limited)
	{
		List<int> list = new List<int>();
		if (Scopes.Count > 0)
		{
			list.Add(Scopes[0]);
		}

		for (int i = 1; i < Scopes.Count; i++)
		{
			int num = Scopes[i];
			if (!limited(num))
			{
				list.Add(num);
			}
		}
		return list;
	}
    }
    public interface ICookingDescriptionServices
    {
        string Text(string key);
        string Format(string key, params object[] args);
        string PropertyName(int baseProperty);
        CookingDescriptionStatus Status(int id);
        bool ScopeLimited(int id);
        IReadOnlyDictionary<int, long> SkillProperties(int entityId);
        IReadOnlyDictionary<int, long> PermanentProperties(int cookingId);
    }
    // Original method bodies. Current parser/player/window owners supply data,
    // localization and scope qualification through explicit ports.
    public static class OfficialCookingEffects
    {
public static Dictionary<int, List<CookingEffectTier>> PrepareTiers(IEnumerable<CookingEffectTier> configs)
	{

		var mCooking2FullInfos = new Dictionary<int, List<CookingEffectTier>>();
		foreach (CookingEffectTier cookingPropEffectFullInfo in configs)
		{
			if (!mCooking2FullInfos.TryGetValue(cookingPropEffectFullInfo.CookingId, out var list))
                mCooking2FullInfos.Add(cookingPropEffectFullInfo.CookingId, list = new List<CookingEffectTier>());
            list.Add(cookingPropEffectFullInfo);
		}
		foreach (List<CookingEffectTier> value in mCooking2FullInfos.Values)
		{
			value.Sort((CookingEffectTier x, CookingEffectTier y) => x.StartCount.CompareTo(y.StartCount));
		}
		foreach (List<CookingEffectTier> value2 in mCooking2FullInfos.Values)
		{
			long endCount = -1L;
			for (int num = value2.Count - 1; num >= 0; num--)
			{
				CookingEffectTier cookingPropEffectFullInfo2 = value2[num];
				cookingPropEffectFullInfo2.EndCount = endCount;
				endCount = cookingPropEffectFullInfo2.StartCount - 1;
			}
		}
	return mCooking2FullInfos;
    }

public static bool TryGetTierInRange(IReadOnlyDictionary<int, List<CookingEffectTier>> tiers, int cookingId, long count, out CookingEffectTier info)
	{
		info = null;
		if (!tiers.TryGetValue(cookingId, out var infos))
		{
			return false;
		}
		foreach (CookingEffectTier item in infos)
		{
			if (item.InRange(count))
			{
				info = item;
				return true;
			}
		}
		return false;
	}

public static void CalcCookingPropValue(CookingPermanentRecipe info, long count, ref Dictionary<int, long> propDict,
        IReadOnlyDictionary<int, List<CookingEffectTier>> tiers, Func<int, int, int, long> readProp)
	{
		CookingPermanentEffect extraInfo = info.Effect;
		if (extraInfo == null || !tiers.TryGetValue(info.Id, out var infos))
		{
			return;
		}

		foreach (int propType in extraInfo.PropTypes)
		{
			long prop = readProp(extraInfo.PropId, info.Rank, propType);
			long num = 0L;
			for (int i = 0; i < infos.Count; i++)
			{
				CookingEffectTier cookingPropEffectFullInfo = infos[i];
				long effectCount = cookingPropEffectFullInfo.GetEffectCount(count);
				if (effectCount <= 0)
				{
					break;
				}
				long num2 = (long)((float)prop * Int2Float(cookingPropEffectFullInfo.Efficiency));
				num += num2 * effectCount;
			}
			MergePropsInPlace(propDict, (propType, num));
		}
	}

private static void MergePropsInPlace(Dictionary<int, long> dest, (int, long) add)
	{
		if (!dest.ContainsKey(add.Item1))
		{
			dest[add.Item1] = 0L;
		}
		dest[add.Item1] += add.Item2;
	}

public static float Int2Float(int val)
	{
		return (float)val / 10000f;
	}

public static string GetPercentText(int val)
	{
		float value = Int2Float(val);
		return GetPercentText(value);
	}
public static string GetPercentText(float value)
	{
		return (int)Math.Round(value * 100f) + "%";
	}

public static string Recovery(float CurePercent, double CureValue, ICookingDescriptionServices services)
	{
		if (CurePercent > 0f && CureValue > 0.0)
		{
			return services.Format("cookingEffectType_recovery_desc2", $"{CurePercent * 100f}%", CureValue);
		}
		if (CurePercent > 0f)
		{
			return services.Format("cookingEffectType_recovery_desc3", $"{CurePercent * 100f}%");
		}
		return services.Format("cookingEffectType_recovery_desc", CureValue);
	}

public static string Buff(int StatusEffectId, ICookingDescriptionServices services)
	{
		CookingDescriptionStatus statusEffectInfo = services.Status(StatusEffectId);
		if (statusEffectInfo == null)
		{
			return string.Empty;
		}
		string empty = string.Empty;
		_ = statusEffectInfo.MaxActivateTimes;
		string text = string.Empty;
		if (statusEffectInfo.ActivateModeType == 0)
		{
			text = services.Text("ui_status_effect_scope_all");
		}
		else if (statusEffectInfo.ActivateModeType == 1)
		{
			List<int> vaildShowScopes = statusEffectInfo.GetVaildShowScopes(services.ScopeLimited);
			for (int i = 0; i < vaildShowScopes.Count; i++)
			{
				int id = vaildShowScopes[i];
				text += services.Text("status_effect_scope_name_" + id);
				if (i < vaildShowScopes.Count - 1)
				{
					text += "·";
				}
			}
		}
		empty += services.Format("cookingEffectType_buff_activeMode", text);
		foreach (int fightStatusId in statusEffectInfo.FightStatusIds)
		{

			IReadOnlyDictionary<int, long> dictionary = services.SkillProperties(fightStatusId);
			Dictionary<long, List<int>> dictionary2 = new Dictionary<long, List<int>>();
			List<int> value = null;
			foreach (KeyValuePair<int, long> item in dictionary)
			{
				if (!dictionary2.TryGetValue(item.Value, out value))
				{
					value = new List<int>();
					dictionary2.Add(item.Value, value);
				}
				value.Add(item.Key);
			}
			List<string> list = new List<string>();
			foreach (KeyValuePair<long, List<int>> item2 in dictionary2)
			{
				string text2 = string.Empty;
				for (int j = 0; j < item2.Value.Count; j++)
				{
					int type = item2.Value[j];
					text2 += services.PropertyName(ToBasePropType(type));
					if (j < item2.Value.Count - 1)
					{
						text2 += "·";
					}
				}
				string arg = ((item2.Key >= 0) ? "+" : string.Empty);
				text2 += $"{arg}{(float)item2.Key / 100f}%";
				list.Add(text2);
			}
			empty += string.Join("，", list);
		}
		string key = (statusEffectInfo.IsReduceOncePerPlay ? "cookingEffectType_buff_desc_playmode" : "cookingEffectType_buff_desc");
		return services.Format(key, empty, statusEffectInfo.MaxActivateTimes);
	}

public static string Permanent(int cookId, ICookingDescriptionServices services)
	{

		string empty = string.Empty;
		IReadOnlyDictionary<int, long> propDict = services.PermanentProperties(cookId);
		Dictionary<long, List<int>> dictionary = new Dictionary<long, List<int>>();
		List<int> value = null;
		foreach (KeyValuePair<int, long> item in propDict)
		{
			if (!dictionary.TryGetValue(item.Value, out value))
			{
				value = new List<int>();
				dictionary.Add(item.Value, value);
			}
			value.Add(item.Key);
		}
		List<string> list = new List<string>();
		foreach (KeyValuePair<long, List<int>> item2 in dictionary)
		{
			string text = string.Empty;
			for (int i = 0; i < item2.Value.Count; i++)
			{
				int type = item2.Value[i];
				text += services.PropertyName(ToBasePropType(type));
				if (i < item2.Value.Count - 1)
				{
					text += "·";
				}
			}
			string arg = ((item2.Key >= 0) ? "+" : string.Empty);
			text += $"{arg}{(float)item2.Key / 100f}%";
			list.Add(text);
		}
		empty = string.Join("·", list);
		return services.Format("cookingEffectType_prop_desc", empty);
	}

public static int ToBasePropType(int type)
	{
		return type switch
		{
			251 => 1,
			252 => 2,
			250 => 3,
			253 => 4,
			262 => 410,
			264 => 411,
			263 => 412,
			265 => 413,
			266 => 414,
			_ => type,
		};
	}
    }
}
