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

public class PropDictionaryForCustom : IDictionary<PropType, long>, ICollection<KeyValuePair<PropType, long>>, IEnumerable<KeyValuePair<PropType, long>>, IEnumerable, IPropDictionary, IReadOnlyDictionary<PropType, long>, IReadOnlyCollection<KeyValuePair<PropType, long>>
{
	public struct Enumerator : IEnumerator<KeyValuePair<PropType, long>>, IEnumerator, IDisposable
	{
		private readonly PropDictionaryForCustom mDict;

		private Dictionary<PropType, long>.Enumerator mSubLongEnumerator;

		private readonly int mVersion;

		private int mIndex;

		private KeyValuePair<PropType, long> mCurrent;

		public readonly KeyValuePair<PropType, long> Current => mCurrent;

		readonly object IEnumerator.Current
		{
			get
			{
				if (mIndex == 0 || mIndex == mDict.Count + 1)
				{
					throw new InvalidOperationException("EnumOpCantHappen");
				}
				return mCurrent;
			}
		}

		public Enumerator(PropDictionaryForCustom dictionary, int getEnumeratorRetType)
		{
			mDict = dictionary;
			if (dictionary.mLongDict != null)
			{
				mSubLongEnumerator = dictionary.mLongDict.GetEnumerator();
			}
			else
			{
				mSubLongEnumerator = default;
			}
			mVersion = dictionary.mVersion;
			mIndex = 0;
			mCurrent = default;
		}

		public bool MoveNext()
		{
			if (mVersion != mDict.mVersion)
			{
				throw new InvalidOperationException("EnumFailedVersion");
			}
			if ((uint)mIndex < (uint)mDict.mIntCount)
			{
				PropType key = mDict.mIntKeys[mIndex];
				long value = mDict.mIntValues[mIndex];
				mCurrent = new KeyValuePair<PropType, long>(key, value);
				mIndex++;
				return true;
			}
			if (mDict.mLongDict != null && mSubLongEnumerator.MoveNext())
			{
				mCurrent = mSubLongEnumerator.Current;
				mIndex++;
				return true;
			}
			mIndex = mDict.Count + 1;
			mCurrent = default;
			return false;
		}

		public void Dispose()
		{
			mSubLongEnumerator.Dispose();
		}

		void IEnumerator.Reset()
		{
			mIndex = 0;
			mCurrent = default;
		}
	}

	private const int kInitDefaultSize = 32;

	private const int kExtendDefaultSize = 32;

	private PropType[] mIntKeys;

	private int[] mIntValues;

	private int mIntCount;

	[AllowNull]
	private Dictionary<PropType, long> mLongDict;

	private int mVersion;

	public IEnumerable<PropType> Keys
	{
		get
		{
			for (int i = 0; i < mIntCount; i++)
			{
				yield return mIntKeys[i];
			}
			if (mLongDict == null)
			{
				yield break;
			}
			foreach (PropType key in mLongDict.Keys)
			{
				yield return key;
			}
		}
	}

	public IEnumerable<long> Values
	{
		get
		{
			for (int i = 0; i < mIntCount; i++)
			{
				yield return mIntValues[i];
			}
			if (mLongDict == null)
			{
				yield break;
			}
			foreach (long value in mLongDict.Values)
			{
				yield return value;
			}
		}
	}

	public int Count => mIntCount + (mLongDict?.Count ?? 0);

	public bool IsReadOnly => false;

	public long this[PropType key]
	{
		get
		{
			return GetValueByKey(key);
		}
		set
		{
			SetValueByKey(key, value);
		}
	}

	ICollection<PropType> IDictionary<PropType, long>.Keys
	{
		get
		{
			if (mLongDict == null)
			{
				return mIntKeys;
			}
			PropType[] array = new PropType[Count];
			if (mIntCount > 0)
			{
				Array.Copy(mIntKeys, array, mIntCount);
			}
			int num = mIntCount;
			foreach (PropType key in mLongDict.Keys)
			{
				array[num++] = key;
			}
			return array;
		}
	}

	ICollection<long> IDictionary<PropType, long>.Values
	{
		get
		{
			int count = Count;
			long[] array = new long[count];
			int i;
			for (i = 0; i < count; i++)
			{
				array[i] = mIntValues[i];
			}
			if (mLongDict != null)
			{
				foreach (long value in mLongDict.Values)
				{
					array[i++] = value;
				}
			}
			return array;
		}
	}

	public PropDictionaryForCustom()
		: this(32)
	{
	}

	public PropDictionaryForCustom(IDictionary<PropType, long> dictionary)
	{
		int num = dictionary.Count((KeyValuePair<PropType, long> itr) => PropDictionaryUtils.IsValueInIntRange(itr.Value));
		int num2 = dictionary.Count - num;
		mIntKeys = new PropType[num];
		mIntValues = new int[num];
		mIntCount = 0;
		mLongDict = ((num2 > 0) ? new Dictionary<PropType, long>(num2) : null);
		foreach (KeyValuePair<PropType, long> item in dictionary)
		{
			Add(item.Key, item.Value);
		}
	}

	public PropDictionaryForCustom(PropDictionaryForCustom dictionary)
	{
		mIntCount = dictionary.mIntCount;
		mIntKeys = new PropType[mIntCount];
		mIntValues = new int[mIntCount];
		Array.Copy(dictionary.mIntKeys, mIntKeys, mIntCount);
		Array.Copy(dictionary.mIntValues, mIntValues, mIntCount);
		if (dictionary.mLongDict != null && dictionary.mLongDict.Count > 0)
		{
			mLongDict = new Dictionary<PropType, long>(dictionary.mLongDict);
		}
	}

	public PropDictionaryForCustom(int intCapacity, int longCapacity = 0)
	{
		mIntKeys = new PropType[intCapacity];
		mIntValues = new int[intCapacity];
		mIntCount = 0;
		mLongDict = ((longCapacity > 0) ? new Dictionary<PropType, long>(longCapacity) : null);
	}

	private void ResizeIntSpace(int intCapacity)
	{
		if (intCapacity >= mIntCount && intCapacity != mIntKeys.Length)
		{
			PropType[] destinationArray = new PropType[intCapacity];
			Array.Copy(mIntKeys, destinationArray, mIntCount);
			mIntKeys = destinationArray;
			int[] destinationArray2 = new int[intCapacity];
			Array.Copy(mIntValues, destinationArray2, mIntCount);
			mIntValues = destinationArray2;
		}
	}

	public void TrimExcess()
	{
		ResizeIntSpace(mIntCount);
		mLongDict?.TrimExcess();
		mVersion++;
	}

	private int IndexOfIntKey(PropType key)
	{
		for (int i = 0; i < mIntCount; i++)
		{
			if (mIntKeys[i] == key)
			{
				return i;
			}
		}
		return -1;
	}

	public bool ContainsKey(PropType key)
	{
		if (IndexOfIntKey(key) < 0)
		{
			return mLongDict?.ContainsKey(key) ?? false;
		}
		return true;
	}

	private bool TryGetDataByIndex(int index, PropType key, out long value)
	{
		if (index >= 0 && index < mIntCount)
		{
			value = mIntValues[index];
			return true;
		}
		if (mLongDict != null)
		{
			return mLongDict.TryGetValue(key, out value);
		}
		value = 0L;
		return false;
	}

	private void RemoveIntValueByIndex(int index)
	{
		int num = index;
		for (int i = index + 1; i < mIntCount; i++)
		{
			mIntKeys[num] = mIntKeys[i];
			mIntValues[num] = mIntValues[i];
			num++;
		}
		mIntCount--;
	}

	private void SaveDataByIndex(int index, PropType key, long value)
	{
		if (index >= 0 && index < mIntCount)
		{
			if (PropDictionaryUtils.IsValueInIntRange(value))
			{
				mIntValues[index] = (int)value;
				return;
			}
			RemoveIntValueByIndex(index);
			if (mLongDict == null)
			{
				mLongDict = new Dictionary<PropType, long>();
			}
			mLongDict[key] = value;
			mVersion++;
			return;
		}
		if (mLongDict != null && mLongDict.ContainsKey(key))
		{
			mLongDict[key] = value;
			return;
		}
		if (PropDictionaryUtils.IsValueInIntRange(value))
		{
			if (mIntCount + 1 > mIntKeys.Length)
			{
				ResizeIntSpace(mIntCount + 32);
			}
			index = mIntCount++;
			mIntKeys[index] = key;
			mIntValues[index] = (int)value;
		}
		else
		{
			if (mLongDict == null)
			{
				mLongDict = new Dictionary<PropType, long>();
			}
			mLongDict[key] = value;
		}
		mVersion++;
	}

	private long GetValueByKey(PropType key)
	{
		int index = IndexOfIntKey(key);
		TryGetDataByIndex(index, key, out var value);
		return value;
	}

	public bool TryGetValue(PropType key, [MaybeNullWhen(false)] out long value)
	{
		int index = IndexOfIntKey(key);
		return TryGetDataByIndex(index, key, out value);
	}

	IEnumerator IEnumerable.GetEnumerator()
	{
		return new Enumerator(this, -1);
	}

	private bool SetValueByKey(PropType key, long value)
	{
		int num = IndexOfIntKey(key);
		SaveDataByIndex(num, key, value);
		return num >= 0;
	}

	public void Add(PropType key, long value)
	{
		int index = IndexOfIntKey(key);
		SaveDataByIndex(index, key, value);
	}

	public void Clear()
	{
		mIntCount = 0;
		mLongDict?.Clear();
		mVersion = 0;
	}

	public bool Remove(PropType key)
	{
		int num = IndexOfIntKey(key);
		if (num >= 0)
		{
			RemoveIntValueByIndex(num);
			return true;
		}
		if (mLongDict != null)
		{
			return mLongDict.Remove(key);
		}
		return false;
	}

	public Enumerator GetEnumerator()
	{
		return new Enumerator(this, -1);
	}

	IEnumerator<KeyValuePair<PropType, long>> IEnumerable<KeyValuePair<PropType, long>>.GetEnumerator()
	{
		return GetEnumerator();
	}

	public void Add(KeyValuePair<PropType, long> item)
	{
		Add(item.Key, item.Value);
	}

	bool ICollection<KeyValuePair<PropType, long>>.Contains(KeyValuePair<PropType, long> item)
	{
		for (int i = 0; i < mIntCount; i++)
		{
			if (mIntKeys[i] == item.Key && mIntValues[i] == item.Value)
			{
				return true;
			}
		}
		if (mLongDict != null)
		{
			return ((ICollection<KeyValuePair<PropType, long>>)mLongDict).Contains(item);
		}
		return false;
	}

	void ICollection<KeyValuePair<PropType, long>>.CopyTo(KeyValuePair<PropType, long>[] array, int index)
	{
		if (index < 0 || array.Length - index < Count)
		{
			throw new ArgumentOutOfRangeException("index");
		}
		for (int i = 0; i < mIntCount; i++)
		{
			array[index++] = new KeyValuePair<PropType, long>(mIntKeys[i], mIntValues[i]);
		}
		if (mLongDict == null)
		{
			return;
		}
		foreach (KeyValuePair<PropType, long> item in mLongDict)
		{
			array[index++] = item;
		}
	}

	bool ICollection<KeyValuePair<PropType, long>>.Remove(KeyValuePair<PropType, long> item)
	{
		for (int i = 0; i < mIntCount; i++)
		{
			if (mIntKeys[i] == item.Key && mIntValues[i] == item.Value)
			{
				RemoveIntValueByIndex(i);
				return true;
			}
		}
		if (mLongDict != null && mLongDict.TryGetValue(item.Key, out var value) && value == item.Value)
		{
			mLongDict.Remove(item.Key);
			return true;
		}
		return false;
	}
}

}
