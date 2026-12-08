// Complete original cooking controller; application owners explicitly supplied.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.Events;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.ItemMergeUI;
using Zjcs.Official.HomeCountControlsUI;
using Zjcs.Official.EquipmentUI;
using ItemInfo = Zjcs.Official.ProfessionUI.IProfessionItemInfo;
using PlayerItemDataWrap = Zjcs.Official.ProfessionUI.IProfessionItemData;
using Player = Zjcs.Official.CookingUI.ICookingViewPlayer;
using CookingInfo = Zjcs.Official.CookingUI.ICookingViewRecipe;
using CookingInfoParser = Zjcs.Official.CookingUI.ICookingViewCatalog;
using ItemType = Zjcs.Official.TreasurePanelData.ItemType;
using ItemComparerType = Zjcs.Official.TreasurePanelData.ItemComparerType;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using Object = UnityEngine.Object;
namespace Zjcs.Official.CookingUI {
[Serializable]
public struct CookingIconEffect {
    public int Id;
    public string EffectIcon;
    public string EffectIconColor;
}

public class ItemIconCooking : ItemIcon
{
    private Func<int, CookingIconEffect> readEffect;
    public void ConfigureCooking(Func<int, CookingIconEffect> value) {
        if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind original cooking icon data while inactive.");
        readEffect = value ?? throw new ArgumentNullException(nameof(value));
    }

	public Image EffectIcon;

	public GameObject EffectIconSlot;

	private ProfessionResourceOperationBag mDisposableBag;
	private IProfessionImageResourceLoader ResourceLoader => ProfessionImageResourceBridge.Resolve(EffectIcon);

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		mDisposableBag = new ProfessionResourceOperationBag();
		RefreshEffectIcon();
	}

	protected override void OnDisableAndInited()
	{
		mDisposableBag?.Dispose();
		base.OnDisableAndInited();
	}

	private void RefreshEffectIcon()
	{
		CookingIconEffect cookingInfo = (readEffect ?? throw new InvalidOperationException("Bind the original cooking icon data."))(myInfo.ClassId);
		string effectIcon = cookingInfo.EffectIcon;
		bool flag = !string.IsNullOrEmpty(effectIcon);
		EffectIconSlot.SetActive(flag);
		if (flag)
		{
			EffectIcon.sprite = mDisposableBag.Add(ResourceLoader.LoadAsset<Sprite>("Assets/Image/" + effectIcon)).Result;
			Color color = default;
			if (string.IsNullOrEmpty(cookingInfo.EffectIconColor))
			{
				((Graphic)EffectIcon).color = Color.white;
			}
			else if (ColorUtility.TryParseHtmlString(cookingInfo.EffectIconColor, out color))
			{
				((Graphic)EffectIcon).color = color;
			}
		}
	}
}

}
