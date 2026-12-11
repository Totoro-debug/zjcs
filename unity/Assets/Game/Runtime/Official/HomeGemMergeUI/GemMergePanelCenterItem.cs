// Original official controller adapter; resource identity is resolved from installed assets.
using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.EquipmentUI;
using NonStackableGemData = Zjcs.Official.HomeGemMergeUI.HomeGemMergeItemData;
using ItemInfo = Zjcs.Official.HomeGemMergeUI.IHomeGemMergeItemInfo;
using GemMergeInfo = Zjcs.Official.HomeGemMergeUI.HomeGemMergeRule;
using GemPartInfo = Zjcs.Official.HomeGemMergeUI.HomeGemMergePartInfo;
using GemType = System.Int32;
using Rank = System.Int32;
using Object = UnityEngine.Object;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using PlayerCostMoneyContent = Zjcs.Official.HomeCurrencyWindowsUI.PlayerCostMoneyContent;
using AwardData = Zjcs.Official.HomeAwardUI.AwardData;
using PlayerMergeGemRequest = Zjcs.Official.HomeGemMergeUI.HomeGemMergeRequest;
using PlayerAwardMsg = Zjcs.Official.HomeGemMergeUI.HomeGemMergeAward;
using PlayerItemDataWrap = Zjcs.Official.HomeGemMergeUI.HomeGemMergeStack;
using Player = Zjcs.Official.HomeGemMergeUI.IHomeGemMergeEquipmentPlayer;
using PlayerEquip = System.Object;
using GemMergeInfoParser = Zjcs.Official.HomeGemMergeUI.IHomeGemMergeCatalog;
using NavigateResult = Zjcs.Official.HomeGemMergeUI.HomeGemMergeNavigateResult;
namespace Zjcs.Official.HomeGemMergeUI {

public class GemMergePanelCenterItem : MonoBehaviour
{
    private IHomeGemMergeViewServices services;
    private IHomeGemMergeViewServices Services => services ?? throw new InvalidOperationException("Bind original gem merge controls before activation.");
    public void Configure(IHomeGemMergeViewServices value) {
        if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind original gem merge controls while inactive.");
        services = value ?? throw new ArgumentNullException(nameof(value));
    }

	public enum State
	{
		Activation,
		Preview,
		Empty
	}

	[SerializeField]
	private ItemIconGem mItemIcon;

	[SerializeField]
	private WorldStateSwitcher<State> mStateSwitcher;

	[SerializeField]
	private WorldStateSwitcher<bool> mHideBgSwitcher;

	private State mCurrentState;


	public ItemIcon MyItemIcon => mItemIcon;

	private void SetState(State state)
	{
		mCurrentState = state;
		mStateSwitcher.SetState(state);
	}

	private void OnEnable()
	{
		mStateSwitcher.SetState(mCurrentState);
	}

	public void Init(int itemIndex, bool showInlaid)
	{
		NonStackableGemData gemDataByIndex = Services.GetGemDataByIndex(itemIndex);
		Init(gemDataByIndex, showInlaid);
	}

	public void Init(NonStackableGemData itemData, bool showInlaid)
	{
		mItemIcon.Init(itemData.ClassId).SetClickPopupInfoDialog().SetBottomName();
		if (showInlaid)
		{
			mItemIcon.ShowInlaid(itemData.EquipPos, itemData.IsEquiped);
		}
		mHideBgSwitcher.SetState(state: false);
		SetState(State.Activation);
	}

	public void InitEmpty()
	{
		SetState(State.Empty);
	}

	public ItemIconGem InitPreview(GemType gemType, Rank playerRank, int rank)
	{
		int itemId = Services.GetItemId(gemType, playerRank, rank);
		mItemIcon.Clear();
		mItemIcon.Init(itemId).SetBottomName().RemoveAllClickListener();
		mItemIcon.SetBottomTextEffect(isEnable: true);
		SetState(State.Preview);
		mHideBgSwitcher.SetState(state: false);
		return mItemIcon;
	}

	public void SetState(bool isActivation)
	{
		SetState((!isActivation) ? State.Preview : State.Activation);
		mHideBgSwitcher.SetState(state: false);
	}

	public void HideBg()
	{
		mHideBgSwitcher.SetState(state: true);
		mItemIcon.ShowInlaid(EquipPos.Boot, inlaid: false);
	}
}
}
