// Fixed official furnace entry controls; explicit shared role services.
using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.Events;
using Zjcs.Official.CookingUI;
using Zjcs.Official.ProfessionUI;
using RedDotItemBase = Zjcs.Official.ProfessionUI.ProfessionRedDotItemBase;
using CookingInfo = Zjcs.Official.CookingUI.ICookingViewRecipe;
using CookingInfoParser = Zjcs.Official.CookingUI.ICookingViewCatalog;
using Player = Zjcs.Official.CookingUI.ICookingViewPlayer;
using PlayerItemDataWrap = Zjcs.Official.ProfessionUI.IProfessionItemData;
using AwardSourceData = System.Object;
using ItemType = Zjcs.Official.TreasurePanelData.ItemType;
using EquipPos = System.Int32;
namespace Zjcs.Official.HomeFurnaceIndicators {

public class GemInlayGo : MonoBehaviour
{
    public IFurnaceIndicatorServices Services { private get; set; }

	[SerializeField]
	private Button GoInlayButton;

	private void Awake()
	{
		((UnityEvent)GoInlayButton.onClick).AddListener((UnityAction)OnGoInlayPanel);
	}

	private void OnGoInlayPanel()
	{
		if (!Services.InlayLimited)
		{
			Services.ShowWeaponInlay(withoutTabGroup: true, hideRedDot: true);
		}
	}
}
}
