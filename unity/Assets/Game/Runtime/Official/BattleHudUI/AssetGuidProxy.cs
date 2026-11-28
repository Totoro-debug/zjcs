namespace Zjcs.Official.BattleHudUI
{
using Object = UnityEngine.Object;
using UIBase = Zjcs.Official.ProfessionUI.UIBase;
using DisposableBag = Zjcs.Official.WorldUI.WorldStatusDisposableBag;
using System;
using UnityEngine;

[Serializable]
public class AssetGuidProxy<T> where T : Object
{
	[SerializeField]
	private string mAssetGuid;

	public string AssetGuid => mAssetGuid;

	public bool IsValid => !string.IsNullOrEmpty(mAssetGuid);
}

}
