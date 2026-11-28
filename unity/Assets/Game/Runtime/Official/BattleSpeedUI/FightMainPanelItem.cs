namespace Zjcs.Official.BattleSpeedUI
{
using Object=UnityEngine.Object;
using GameUIBase=Zjcs.Official.BattleHudUI.GameUIBase;
using FightPanelModuleBase=Zjcs.Official.BattleHudUI.FightPanelModuleBase;
using IFightMainPanelCommonContext=Zjcs.Official.BattleHudUI.IFightMainPanelCommonContext;
using FightMainPanelExtBehaviour=Zjcs.Official.BattleHudUI.FightMainPanelExtBehaviour;
using EVisibilityOwner=Zjcs.Official.BattleHudUI.EVisibilityOwner;
using ISyncRotateAnimationProvider=Zjcs.Official.BattleHudUI.ISyncRotateAnimationProvider;
using MyFight=Zjcs.Official.BattleHudUI.BattleHudFight;
using UIBase=Zjcs.Official.ProfessionUI.UIBase;
using MultiLanguageText=Zjcs.Official.WorldUI.WorldMultiLanguageText;
using CountRedDotImage=Zjcs.Official.WorldUI.WorldCountRedDotImage;
using IStateConfig=Zjcs.Official.World.NativeLabelUI.IStateConfig;
using StateConfigValue=Zjcs.Official.World.NativeLabelUI.StateConfigValue;
using System;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

public class FightMainPanelItem : GameUIBase
{
	public Button Btn;

	public Zjcs.Official.World.NativeLabelUI.StateSwitcher<bool> StateSwitcher;

	public GameObject LockedGO;

	public GameObject RedDotGO;

	public CountRedDotImage BlueDot;

	private bool mIsLocked;

	private Action mOnBtnClickAction;

	public bool IsLocked => mIsLocked;

	public void SetClickedAction(Action action)
	{
		mOnBtnClickAction = action;
	}

	public void SetCanClickBtn(bool canClickBtn)
	{
		((Selectable)Btn).interactable = canClickBtn;
	}

	public void SetLocked(bool locked)
	{
		LockedGO.SetActive(locked);
	}

	public void SetRedDotActive(bool isActive)
	{
		RedDotGO.SetActive(isActive);
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		((UnityEvent)Btn.onClick).AddListener((UnityAction)OnBtnClicked);
	}

	protected override void OnDisableAndInited()
	{
		((UnityEvent)Btn.onClick).RemoveListener((UnityAction)OnBtnClicked);
		base.OnDisableAndInited();
	}

	private void OnBtnClicked()
	{
		mOnBtnClickAction?.Invoke();
	}
}

}
