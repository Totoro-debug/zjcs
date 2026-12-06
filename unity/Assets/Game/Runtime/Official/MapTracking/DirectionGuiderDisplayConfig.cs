using Object = UnityEngine.Object;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeLabelUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using Zjcs.Official.World.NativeTerrain.Common;
using EcEntityIdentifier = Zjcs.Official.StoryPlayables.EcEntityIdentifier;
namespace Zjcs.Official.MapTracking
{
using Object = UnityEngine.Object;
using System;
using System.Collections.Generic;
using UnityEngine;
public class DirectionGuiderDisplayConfig : ScriptableObject
{
	public enum RelationType
	{
		Parallel,
		Replace,
		Discard
	}

	[Serializable]
	public class ConfigData
	{
		public DirectionGuiderItemType GuiderItemType;

		public List<ADirectionGuiderItemUIBase> ItemUIList;

		[Header("是否显示该类型全部航标")]
		public bool IsShowAll;

		[Header("是否显示在大地图上")]
		public bool IsShowInMap;

		[Header("是否同时存在多个相同航标")]
		public bool IsExistMultiple;

		[Header("已存在相同航标时顶替之前")]
		public bool ReplaceExist;
	}

	[Header("航标数据")]
	public List<ConfigData> ConfigDatas;

	[Header("顶替关系")]
	public MonoDictionary<DirectionGuiderItemType, MonoDictionary<DirectionGuiderItemType, RelationType>> RelationDict;

	private Dictionary<DirectionGuiderItemType, Dictionary<DirectionGuiderItemType, RelationType>> mReversRelationDict = new Dictionary<DirectionGuiderItemType, Dictionary<DirectionGuiderItemType, RelationType>>();

	private Dictionary<DirectionGuiderItemType, Dictionary<DirectionGuiderItemType, RelationType>> ReversRelationDict
	{
		get
		{
			if (RelationDict == null)
			{
				return null;
			}
			if (mReversRelationDict.Count <= 0)
			{
				foreach (KeyValuePair<DirectionGuiderItemType, MonoDictionary<DirectionGuiderItemType, RelationType>> item in RelationDict)
				{
					DirectionGuiderItemType key = item.Key;
					foreach (KeyValuePair<DirectionGuiderItemType, RelationType> item2 in item.Value)
					{
						DirectionGuiderItemType key2 = item2.Key;
						if (!mReversRelationDict.TryGetValue(key2, out var value))
						{
							value = new Dictionary<DirectionGuiderItemType, RelationType>();
							mReversRelationDict.Add(key2, value);
						}
						value.Add(key, item2.Value);
					}
				}
			}
			return mReversRelationDict;
		}
	}

	public ConfigData GetConfigData(DirectionGuiderItemType guiderItemType)
	{
		foreach (ConfigData configData in ConfigDatas)
		{
			if (configData.GuiderItemType == guiderItemType)
			{
				return configData;
			}
		}
		UnityEngine.Debug.LogError("Official playable diagnostic");
		return null;
	}

	public RelationType GetRelationType(DirectionGuiderItemType oldType, DirectionGuiderItemType newType)
	{
		if (!RelationDict.TryGetValue(oldType, out var value))
		{
			return RelationType.Parallel;
		}
		if (!value.TryGetValue(newType, out var value2))
		{
			return RelationType.Parallel;
		}
		return value2;
	}

	public IEnumerable<DirectionGuiderItemType> GetReplaceType(DirectionGuiderItemType newType)
	{
		if (!ReversRelationDict.TryGetValue(newType, out var value))
		{
			yield break;
		}
		foreach (KeyValuePair<DirectionGuiderItemType, RelationType> item in value)
		{
			if (item.Value == RelationType.Replace)
			{
				yield return item.Key;
			}
		}
	}

	public IEnumerable<DirectionGuiderItemType> GetDiscardType(DirectionGuiderItemType newType)
	{
		if (!ReversRelationDict.TryGetValue(newType, out var value))
		{
			yield break;
		}
		foreach (KeyValuePair<DirectionGuiderItemType, RelationType> item in value)
		{
			if (item.Value == RelationType.Discard)
			{
				yield return item.Key;
			}
		}
	}
}

}
