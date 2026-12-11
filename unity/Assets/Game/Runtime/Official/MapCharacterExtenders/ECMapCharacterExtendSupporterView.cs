namespace Zjcs.Official.MapCharacterExtenders
{
// Complete selected current source source with explicit existing-world boundaries.
using Object = UnityEngine.Object;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityTransformViews;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.MapCharacterEffects;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.World.NativeTerrain.Common;
using System;
using System.Collections.Generic;
using UnityEngine;

[System.Serializable]
public class ECMapCharacterExtendSupporterView : ECViewBase
{
	[SerializeField]
	private Transform mSlot;

	public IMapCharacterExtendScene Scene { get; set; }

	[SerializeField]
	private MonoDictionary<MapCharacterExtendSupporterType, AssetGuidProxy<GameObject>> mSupporterPrefabDict;

	private Dictionary<MapCharacterExtendSupporterType, IMapCharacterExtendSupporter> mSupporterDict = new Dictionary<MapCharacterExtendSupporterType, IMapCharacterExtendSupporter>();

	private ProfessionResourceOperationBag mDisposableBag = new ProfessionResourceOperationBag();

	public IProfessionImageResourceLoader ResourceLoader { get; set; }

	public IMapCharacterExtendSupporter GetExtenderSupporter(MapCharacterExtendSupporterType type)
	{
		if (!mSupporterDict.TryGetValue(type, out var value))
		{
			if (!LoadExtenderSupporter(type, out value))
			{
				return null;
			}
			mSupporterDict[type] = value;
		}
		return value;
	}

	private bool LoadExtenderSupporter(MapCharacterExtendSupporterType type, out IMapCharacterExtendSupporter supporter)
	{
		supporter = null;
		if (!mSupporterPrefabDict.TryGetValue(type, out var value))
		{
			return false;
		}
		IProfessionAssetOperation<GameObject> assetOperationHandle = ResourceLoader.LoadAssetByGuid<GameObject>(value.AssetGuid);
		if ((Object)(object)assetOperationHandle.Result == (Object)null)
		{
			return false;
		}
		mDisposableBag.Add((IDisposable)assetOperationHandle);
		GameObject val = MapCharacterExtendInstantiation.Instantiate(Scene, assetOperationHandle.Result, mSlot);
		if ((Object)(object)val == (Object)null)
		{
			return false;
		}
		supporter = val.GetComponent<IMapCharacterExtendSupporter>();
		return supporter != null;
	}

	protected override void Unload()
	{
		mSupporterDict.Clear();
		mDisposableBag.Dispose();
		mDisposableBag = new ProfessionResourceOperationBag();
		base.Unload();
	}
}

}
