namespace Zjcs.Official.LanguageGraphics
{
using Object = UnityEngine.Object;
using LanguageType = Zjcs.Official.World.NativeLabelUI.Framework.LanguageType;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Official.World.NativeMap13Labels;
using Zjcs.Official.World.Map13MiniMap;
using Zjcs.Official.WorldUI;
using System;
using System.Collections.Generic;
using Common;
using UnityEngine;

[CreateAssetMenu(fileName = "LanguageRegionImageConfig", menuName = "ScriptableConfig/LanguageRegionImageConfig", order = 1)]
public class LanguageRegionImageConfig : ScriptableObject
{
	[Serializable]
	private struct KeyValuePair<K, V>
	{
		public K Key;

		public V Value;
	}

	[Serializable]
	private class SerializableDictionary<K, V>
	{
		public List<KeyValuePair<K, V>> Pairs = new List<KeyValuePair<K, V>>();

		public Dictionary<K, V> ToDictionary()
		{
			Dictionary<K, V> dictionary = new Dictionary<K, V>();
			foreach (KeyValuePair<K, V> pair in Pairs)
			{
				dictionary[pair.Key] = pair.Value;
			}
			return dictionary;
		}

		public void FromDictionary(Dictionary<K, V> dict)
		{
			Pairs.Clear();
			foreach (System.Collections.Generic.KeyValuePair<K, V> item in dict)
			{
				Pairs.Add(new KeyValuePair<K, V>
				{
					Key = item.Key,
					Value = item.Value
				});
			}
		}
	}

	[SerializeField]
	private RegionCodeEnum mDefaultRegion;

	[SerializeField]
	private LanguageType mDefaultLanguage;

	[SerializeField]
	private SerializableDictionary<RegionCodeEnum, SerializableDictionary<LanguageType, Sprite>> mImageDict;

	private Dictionary<RegionCodeEnum, Dictionary<LanguageType, Sprite>> _ImageDict = new Dictionary<RegionCodeEnum, Dictionary<LanguageType, Sprite>>();

	private Dictionary<RegionCodeEnum, Dictionary<LanguageType, Sprite>> ImageDict
	{
		get
		{
			if (_ImageDict.Count <= 0)
			{
				foreach (System.Collections.Generic.KeyValuePair<RegionCodeEnum, SerializableDictionary<LanguageType, Sprite>> item in mImageDict.ToDictionary())
				{
					_ImageDict.Add(item.Key, item.Value.ToDictionary());
				}
			}
			return _ImageDict;
		}
	}

	private Dictionary<LanguageType, Sprite> CurrentLanguageImageDict
	{
		get
		{
			if (ImageDict.TryGetValue(RegionCodeEnum.CN, out var value))
			{
				return value;
			}
			return ImageDict[mDefaultRegion];
		}
	}

	public Sprite GetSprite(LanguageType languageType)
	{
		//IL_0006: Unknown result type (might be due to invalid IL or missing references)
		//IL_0019: Unknown result type (might be due to invalid IL or missing references)
		if (CurrentLanguageImageDict.TryGetValue(languageType, out var value))
		{
			return value;
		}
		return CurrentLanguageImageDict[mDefaultLanguage];
	}
}

}
