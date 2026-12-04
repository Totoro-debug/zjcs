using System;
using System.Collections.Generic;
using UnityEngine;

namespace Zjcs.Official.PayRebate
{
    public enum ECurrencyType {
        CNY,
        USD,
        JPY,
        KRW
    }

    public sealed class TopUpRebateSetting
    {
        public readonly Dictionary<ECurrencyType, int> MinStarValue;
        public readonly int VoucherPercent;
        public TopUpRebateSetting(Dictionary<ECurrencyType, int> minimums, int percent)
        { MinStarValue = minimums ?? throw new ArgumentNullException(nameof(minimums)); VoucherPercent = percent; }
    }

    // Native arithmetic and formula formatting; the host supplies selected settings and currency.
    public static class TopUpRebateCalculator
    {
	public static int GetCurrentVoucher(long starValue, ECurrencyType currencyType, IReadOnlyList<TopUpRebateSetting> topUpRebateSetting)
	{
		if (starValue <= 0)
		{
			return 0;
		}
		float num = 0f;
		int count = topUpRebateSetting.Count;
		long num2 = starValue;
		for (int num3 = count - 1; num3 >= 0; num3--)
		{
			TopUpRebateSetting topUpRebateSetting2 = topUpRebateSetting[num3];
			if (num2 > topUpRebateSetting2.MinStarValue[currencyType])
			{
				long num4 = num2 - topUpRebateSetting2.MinStarValue[currencyType];
				num2 -= num4;
				num += (float)(num4 * topUpRebateSetting[num3].VoucherPercent) / 100f;
			}
		}
		return Mathf.CeilToInt(num);
	}

	public static string GetCurrentVoucherFormulaString(long starValue, ECurrencyType currencyType, IReadOnlyList<TopUpRebateSetting> topUpRebateSetting)
	{
		int count = topUpRebateSetting.Count;
		if (starValue <= 0)
		{
			return $"(0 * {topUpRebateSetting[0].VoucherPercent}%) = 0";
		}
		float num = 0f;
		string[] array = new string[count];
		long num2 = starValue;
		int num3 = 0;
		for (int num4 = count - 1; num4 >= 0; num4--)
		{
			TopUpRebateSetting topUpRebateSetting2 = topUpRebateSetting[num4];
			if (num2 > topUpRebateSetting2.MinStarValue[currencyType])
			{
				long num5 = num2 - topUpRebateSetting2.MinStarValue[currencyType];
				num2 -= num5;
				num += (float)(num5 * topUpRebateSetting[num4].VoucherPercent) / 100f;
				array[num4] = $"({num5} * {topUpRebateSetting2.VoucherPercent}%)";
				num3++;
			}
		}
		string arg = string.Join(" + ", array, 0, num3);
		return $"{arg} = {Mathf.CeilToInt(num)}";
	}
    }
}
