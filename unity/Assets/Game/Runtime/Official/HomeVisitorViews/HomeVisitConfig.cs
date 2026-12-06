// Selected official visitor view/data; see its source receipt.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;
using Zjcs.Official.HomeEntityBindings;
using Zjcs.Official.HomeVisitorMotion;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeVisitorViews
{
public class HomeVisitConfig : ScriptableObject
{
	[SerializeField]
	private Zjcs.Official.ProfessionUI.MonoDictionary<int, Vector3> mNpcGiftOffsetDict;

	[SerializeField]
	private Zjcs.Official.ProfessionUI.MonoDictionary<int, AssetGuidProxy<Sprite>> mGiftIconAssetProxyDict;

	public Vector3 GetNpcGiftOffset(int npcBodyType)
	{
		if (mNpcGiftOffsetDict != null && mNpcGiftOffsetDict.TryGetValue(npcBodyType, out var value))
		{
			return value;
		}
		return Vector3.zero;
	}

	public AssetGuidProxy<Sprite> GetGiftIconAssetProxy(int quality)
	{
		if (mGiftIconAssetProxyDict != null && mGiftIconAssetProxyDict.TryGetValue(quality, out var value))
		{
			return value;
		}
		return null;
	}
}
}
