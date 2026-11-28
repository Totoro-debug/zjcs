namespace Zjcs.Official.BattleHudUI
{
using Object = UnityEngine.Object;
using UIBase = Zjcs.Official.ProfessionUI.UIBase;
using DisposableBag = Zjcs.Official.WorldUI.WorldStatusDisposableBag;
using System;
using UnityEngine;

[Serializable]
public struct FightPanelModuleSlotProxy
{
	[SerializeField]
	private AssetGuidProxy<GameObject> mAssetGuidProxy;

	[SerializeField]
	private Transform mSlot;

	public AssetGuidProxy<GameObject> AssetGuidProxy => mAssetGuidProxy;

	public Transform Slot => mSlot;

	public bool HasSlot => (Object)(object)mSlot != (Object)null;

	public bool HasAsset
	{
		get
		{
			if (mAssetGuidProxy != null)
			{
				return mAssetGuidProxy.IsValid;
			}
			return false;
		}
	}

	public bool IsValid
	{
		get
		{
			if (HasSlot)
			{
				return HasAsset;
			}
			return false;
		}
	}
}

}
