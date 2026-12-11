// Fixed official source current source; original furnace decompose controller.
using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.Events;
using UnityEngine.Serialization;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using PlayerItemDataWrap = Zjcs.Official.HomeDecomposeUI.HomeDecomposeItemData;
using Player = Zjcs.Official.HomeDecomposeUI.IHomeDecomposePlayer;
using ItemInfo = Zjcs.Official.HomeDecomposeUI.IHomeDecomposeItemInfo;
using DecomposeItemComparer = Zjcs.Official.HomeDecomposeUI.IHomeDecomposeItemComparer;
using ItemType = Zjcs.Official.TreasurePanelData.ItemType;
using EquipPos = System.Int32;
using PlayerItemStatus = System.Int32;
using Rank = System.Int32;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeDecomposeUI {
internal static class HomeDecomposeCollections {
public static void AddToDictCollection<T1, T2, T3>(IDictionary<T1, T2> dict, T1 key, T3 value) where T2 : ICollection<T3>, new()
	{
		if (!dict.TryGetValue(key, out var value2))
		{
			value2 = new T2();
			dict.Add(key, value2);
		}
		value2.Add(value);
	}
public static bool RemoveFromDictCollection<T1, T2, T3>(IDictionary<T1, T2> dict, T1 key, T3 value) where T2 : ICollection<T3>, new()
	{
		if (!dict.TryGetValue(key, out var value2))
		{
			return false;
		}
		return value2.Remove(value);
	}
} }
