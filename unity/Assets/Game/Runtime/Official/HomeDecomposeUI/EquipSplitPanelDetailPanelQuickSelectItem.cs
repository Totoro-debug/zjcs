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

public class EquipSplitPanelDetailPanelQuickSelectItem : MonoBehaviour
{
	public enum SplitType
	{
		None,
		WhiteEquip,
		BlueEquip,
		PurpleEquip,
		OrangeEquip,
		GoldEquip,
		RedEquip,
		RainbowEquip,
		PetPiece,
		TreasurePiece,
		PetAbilityFood
	}

	public Button Btn;

	[FormerlySerializedAs("Quality")]
	public SplitType QuickSelectSplitType;

	public MultiLanguageText QualityText;

	public Func<EquipSplitPanelDetailPanelQuickSelectItem, EquipSplitPanelSelectedType> OnClickQuickSelect;

	[SerializeField]
	private WorldStateSwitcher<EquipSplitPanelSelectedType> mStateSwitcher;

	private EquipSplitPanelSelectedType mCurrentType;

	public EquipSplitPanelSelectedType CurrentType => mCurrentType;

	private void Awake()
	{
		((UnityEvent)Btn.onClick).AddListener((UnityAction)OnBtnClick);
		QualityText.SetKey("SplitType." + QuickSelectSplitType);
	}

	private void OnBtnClick()
	{
		if (OnClickQuickSelect != null)
		{
			mCurrentType = OnClickQuickSelect(this);
		}
		Refresh();
	}

	public void Init(int selectedCount, int totalCount)
	{
		if (selectedCount == 0 && totalCount != 0)
		{
			mCurrentType = EquipSplitPanelSelectedType.None;
		}
		else if (selectedCount != 0 || totalCount != 0 || mCurrentType == EquipSplitPanelSelectedType.Part)
		{
			if (selectedCount < totalCount)
			{
				mCurrentType = EquipSplitPanelSelectedType.Part;
			}
			else
			{
				mCurrentType = EquipSplitPanelSelectedType.All;
			}
		}
		Refresh();
	}

	public void Clear()
	{
		mCurrentType = EquipSplitPanelSelectedType.None;
	}

	private void Refresh()
	{
		mStateSwitcher.SetState(mCurrentType);
	}
}
}
