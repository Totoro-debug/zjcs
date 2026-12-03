using System;
using System.Collections.Generic;
namespace Zjcs.Official.ItemSources
{
public sealed class ItemSourceRewardProbabilities
{
    readonly IItemSourceRewardTables tables;
    public ItemSourceRewardProbabilities(IItemSourceRewardTables tables) { this.tables = tables ?? throw new ArgumentNullException(nameof(tables)); }
public List<(int, double)> GetRewardItemsAndProbabilities(int ruleId, ItemSourceRewardDataHub dataHub, List<IItemSourceRewardFilter> itemFilters = null)
	{
		List<(int, double)> list = new List<(int, double)>();
		Dictionary<int, int> dictionary = new Dictionary<int, int>();
		IItemSourceRewardTables itemInfoParser = tables;
		IItemSourceRewardTables randomRewardInfoParser = tables;
		double num = 0.0;
		ItemSourceRewardRule rewardRuleInfo = tables.Get(ruleId, dataHub);
		for (int i = 0; i < rewardRuleInfo.IdList.Count; i++)
		{
			int key = rewardRuleInfo.IdList[i];
			ItemSourceRewardItem itemInfo = itemInfoParser.GetItem(key);
			if (itemInfo.ItemType == 110)
			{
				ItemSourceRewardSelector<ItemSourceRewardItem> itemListByPackage = randomRewardInfoParser.GetItemListByPackage(itemInfo.ClassId, dataHub);
				if (itemListByPackage == null || itemListByPackage.Count == 0)
				{

					tables.ReportError("GetRewardItemsAndProbabilities");
					continue;
				}
				RemoveInvalidItem(itemFilters, itemListByPackage);
				for (int j = 0; j < itemListByPackage.Count; j++)
				{
					ItemSourceRewardItem itemAt = itemListByPackage.GetItemAt(j);
					dictionary.TryAdd(itemAt.ClassId, 0);
					float ratioWeight = itemListByPackage.GetRatioWeight(j, rewardRuleInfo.WeightList[i]);
					dictionary[itemAt.ClassId] += (int)ratioWeight;
					num += (double)ratioWeight;
				}
			}
			else
			{
				if (!dictionary.TryGetValue(key, out var value))
				{
					dictionary.Add(key, value);
				}
				dictionary[key] += rewardRuleInfo.WeightList[i];
				num += (double)rewardRuleInfo.WeightList[i];
			}
		}
		if (num <= 0.0)
		{

			tables.ReportError("GetRewardItemsAndProbabilities");
			return list;
		}
		foreach (KeyValuePair<int, int> item2 in dictionary)
		{
			double item = (double)item2.Value / num;
			list.Add((item2.Key, item));
		}
		return list;
	}
private static void RemoveInvalidItem(List<IItemSourceRewardFilter> itemFilters, ItemSourceRewardSelector<ItemSourceRewardItem> randomItemList)
	{
		for (int num = randomItemList.Count - 1; num >= 0; num--)
		{
			if (!IsItemValidByFilter(randomItemList.GetItemAt(num), itemFilters))
			{
				randomItemList.RemoveAt(num);
			}
		}
	}

public static bool IsItemValidByFilter(ItemSourceRewardItem itemInfo, List<IItemSourceRewardFilter> filters)
	{
		if (filters == null || filters.Count == 0)
		{
			return true;
		}
		for (int i = 0; i < filters.Count; i++)
		{
			if (!filters[i].CheckValid(itemInfo))
			{
				return false;
			}
		}
		return true;
	}

}
public class ItemSourceRewardSelector<T>
{
    readonly Action<string> diagnostics;
    protected int mTotalWeight;
    protected List<int> mWeights, mPrefixSumWeights;
    protected List<T> mElements;
    public int Count => mElements.Count;
    public ItemSourceRewardSelector(Action<string> report) : this() { diagnostics = report ?? throw new ArgumentNullException(nameof(report)); }
protected void CalcWeight()
	{
		mTotalWeight = 0;
		mPrefixSumWeights.Clear();
		if (mElements != null && mElements.Count != mWeights.Count)
		{

			ReportError("CalcWeight");
		}
		else
		{
			for (int i = 0; i < mWeights.Count; i++)
			{
				mTotalWeight += mWeights[i];
				mPrefixSumWeights.Add(mTotalWeight);
			}
		}
	}
public float GetRatioWeight(int index, int refTotalWeight)
	{
		if (mTotalWeight <= 0)
		{

			ReportError("GetRatioWeight");
			return 0f;
		}
		return (float)(mWeights[index] * refTotalWeight) / (float)mTotalWeight;
	}
public ItemSourceRewardSelector()
	{
		mWeights = new List<int>();
		mElements = new List<T>();
		mPrefixSumWeights = new List<int>();
	}
public void Add(T element, int weight)
	{
		mElements.Add(element);
		mWeights.Add(weight);
		CalcWeight();
	}
public void RemoveAt(int index)
	{
		if (mElements.Count - 1 < index)
		{

			ReportError("RemoveAt");
		}
		else
		{
			mElements.RemoveAt(index);
			mWeights.RemoveAt(index);
			CalcWeight();
		}
	}
public T GetItemAt(int index)
	{
		return mElements[index];
	}
public int GetWeightAt(int index)
	{
		return mWeights[index];
	}

    void ReportError(string method) { diagnostics?.Invoke(method); }
}
}
