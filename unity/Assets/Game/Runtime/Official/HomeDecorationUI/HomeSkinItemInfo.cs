// Selected original decoration card; typed player services only.
using System;
using System.Linq;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using ItemInfo = Zjcs.Official.ProfessionUI.IProfessionItemInfo;
using PlayerItemDataWrap = Zjcs.Official.ProfessionUI.IProfessionItemData;
namespace Zjcs.Official.HomeDecorationUI
{

public struct HomeSkinItemInfo : IEquatable<HomeSkinItemInfo>
{
	public ItemInfo ItemInfo;

	public bool IsPreview;

	public static bool operator ==(HomeSkinItemInfo lhs, HomeSkinItemInfo rhs)
	{
		if (lhs.ItemInfo == rhs.ItemInfo)
		{
			return lhs.IsPreview == rhs.IsPreview;
		}
		return false;
	}

	public static bool operator !=(HomeSkinItemInfo lhs, HomeSkinItemInfo rhs)
	{
		return !(lhs == rhs);
	}

	public bool Equals(HomeSkinItemInfo other)
	{
		if (ItemInfo == other.ItemInfo)
		{
			return IsPreview == other.IsPreview;
		}
		return false;
	}

	public override bool Equals(object obj)
	{
		if (obj is HomeSkinItemInfo other)
		{
			return Equals(other);
		}
		return false;
	}

	public override int GetHashCode()
	{
		return HashCode.Combine<ItemInfo, bool>(ItemInfo, IsPreview);
	}
}

}
