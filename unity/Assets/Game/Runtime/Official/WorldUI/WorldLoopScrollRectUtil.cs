using UnityEngine;
using UnityEngine.UI;
namespace Zjcs.Official.WorldUI
{public static class WorldLoopScrollRectUtil
{
public static GameObject GetItemByIndex(this LoopScrollRectBase scrollRect, int index)
	{
		if ((Object)(object)scrollRect.content == (Object)null)
		{
			return null;
		}
		if (index < scrollRect.ItemTypeStart || index > scrollRect.ItemTypeEnd)
		{
			return null;
		}
		int num = index - scrollRect.ItemTypeStart;
		if (num < 0 || num >= ((Transform)scrollRect.content).childCount)
		{
			return null;
		}
		Transform child = ((Transform)scrollRect.content).GetChild(num);
		if ((Object)(object)child == (Object)null)
		{
			return null;
		}
		return ((Component)child).gameObject;
	}
}
}
